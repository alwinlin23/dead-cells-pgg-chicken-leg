"""Edit a few functions and constant pools in the supported HashLink build."""

from dataclasses import dataclass
from hashlib import sha256
from struct import iter_unpack, pack, unpack_from


BOOT_HASH = "3d0b4b5b0b297e42e312887fe4f3e781a1f459a84a543e839850a6511ecdd84e"
BUILD = "23762174"

# HashLink v4 opcodes. Negative widths encode a variable operand list.
OPCODES = dict(enumerate(zip(
    "mov int float bool bytes string null add sub mul sdiv udiv smod umod shl sshr ushr and or xor "
    "neg not incr decr call0 call1 call2 call3 call4 calln method this closure static_closure "
    "instance_closure virtual_closure global set_global field set get_this set_this dyn_get dyn_set "
    "if_true if_false if_null if_not_null if_lt if_ge if_gt if_le if_ult if_uge if_not_lt if_not_ge "
    "if_eq if_ne jump dyn sfloat ufloat to_int safe_cast cast virtual label ret throw rethrow switch "
    "null_check trap end_trap get_i8 get_i16 get_mem array set_i8 set_i16 set_mem set_array new "
    "array_size type get_type get_tid ref unref set_ref make_enum enum_alloc enum_index enum_field "
    "set_enum_field assert ref_data ref_offset nop".split(),
    (2, 2, 2, 2, 2, 2, 1, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3,
     2, 2, 1, 1, 2, 3, 4, 5, 6, -1, -1, -1, -1, 2, 3, 3, 2, 2, 3, 3,
     2, 2, 3, 3, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 1, 2,
     2, 2, 2, 2, 2, 2, 0, 1, 1, 1, -1, 1, 2, 1, 3, 3, 3, 3, 3, 3,
     3, 3, 1, 2, 2, 2, 2, 2, 2, 2, -1, 2, 2, 4, 3, 0, 2, 3, 0),
)))
OP_VALUES = {name: opcode for opcode, (name, _) in OPCODES.items()}


def encode(value):
    magnitude = abs(value)
    if 0 <= value < 128:
        return bytes([value])
    if magnitude < 8192:
        return ((0xA000 if value < 0 else 0x8000) | magnitude).to_bytes(2, "big")
    return ((0xE0000000 if value < 0 else 0xC0000000) | magnitude).to_bytes(4, "big")


class Reader:
    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos

    def byte(self):
        value = self.data[self.pos]
        self.pos += 1
        return value

    def number(self):
        first = self.byte()
        if first < 128:
            return first
        trailing = 3 if first & 64 else 1
        value = (first & 31) << (8 * trailing)
        value |= int.from_bytes(self.data[self.pos:self.pos + trailing], "big")
        self.pos += trailing
        return -value if first & 32 else value

    def numbers(self, count):
        return tuple(self.number() for _ in range(count))


def debug_positions(count, source):
    file, line = source
    runs, remainder = divmod(count - 1, 15)
    data = bytes([1 | ((file >> 8) << 1), file & 255]) + (line << 3).to_bytes(3, "little")
    data += bytes([62]) * runs
    if remainder:
        data += bytes([2 | (remainder << 2)])
    return data + b"\0"  # No local-name annotations in the patched function.


@dataclass(frozen=True)
class Label:
    name: object


def call(result, function, *registers):
    count = len(registers)
    return (f"call{count}" if count <= 4 else "calln", result, function, *registers)


class Function:
    def __init__(self, boot, start, end, source):
        self.start = start
        self.end = end
        self.source = source
        reader = Reader(boot, start)
        self.signature, self.id, count_regs, count_ops = reader.numbers(4)
        self.registers = list(reader.numbers(count_regs))
        self.ops = []
        for index in range(count_ops):
            name, width = OPCODES[reader.byte()]
            if name == "switch":
                reg, cases = reader.numbers(2)
                args = (reg, *(Label(index + 1 + n) for n in reader.numbers(cases + 1)))
            elif width < 0:
                head = reader.numbers(2)
                args = (*head, *reader.numbers(reader.byte()))
            else:
                args = reader.numbers(width)
                if name.startswith("if_") or name in ("jump", "trap"):
                    args = (*args[:-1], Label(index + 1 + args[-1]))
            self.ops.append((name, *args))
        self.before = {}

    def reg(self, *types):
        start = len(self.registers)
        self.registers.extend(types)
        return range(start, start + len(types))

    def insert(self, at, *instructions):
        if not 0 <= at <= len(self.ops):
            raise ValueError(f"Invalid insertion point in HashLink function {self.id}: {at}")
        self.before.setdefault(at, []).extend(instructions)

    def assemble(self):
        instructions = []
        labels = {}
        for index in range(len(self.ops) + 1):
            labels[Label(index)] = len(instructions)
            for inst in self.before.get(index, ()):
                if isinstance(inst, Label):
                    if inst in labels:
                        raise ValueError(f"Duplicate label in HashLink function {self.id}: {inst.name}")
                    labels[inst] = len(instructions)
                else:
                    instructions.append(inst)
            if index < len(self.ops):
                instructions.append(self.ops[index])
        body = bytearray()
        for index, (name, *params) in enumerate(instructions):
            opcode = OP_VALUES[name]
            args = [labels[n] - index - 1 if isinstance(n, Label) else n for n in params]
            body.append(opcode)
            if name == "switch":
                args.insert(1, len(args) - 2)
            elif OPCODES[opcode][1] < 0:
                # A call's register count is an unsigned byte, not an encoded index.
                body.extend(encode(args[0]) + encode(args[1]) + bytes([len(args) - 2]))
                args = args[2:]
            body.extend(b"".join(map(encode, args)))
        prefix = (self.signature, self.id, len(self.registers), len(instructions), *self.registers)
        return b"".join(map(encode, prefix)) + body + debug_positions(len(instructions), self.source)


class Boot:
    def __init__(self, data, *, check=True):
        if check and sha256(data).hexdigest() != BOOT_HASH:
            raise ValueError(f"游戏版本不匹配。当前支持 macOS Steam 构建 {BUILD}。")
        self.data = data
        reader = Reader(data, 4)
        self.header = list(reader.numbers(10))
        self.pool_start = reader.pos
        _, int_count, float_count, string_count, *_ = self.header
        int_end = self.pool_start + int_count * 4
        float_end = int_end + float_count * 8
        self.ints = [n for (n,) in iter_unpack("<i", data[self.pool_start:int_end])]
        self.floats = data[int_end:float_end]
        size, = unpack_from("<I", data, float_end)
        pos = float_end + 4
        reader.pos = pos + size
        self.strings = []
        for length in reader.numbers(string_count):
            self.strings.append(data[pos:pos + length])
            pos += length + 1
        self.pool_end = reader.pos
        self.int_ids = {value: index for index, value in enumerate(self.ints)}
        self.string_ids = {value: index for index, value in enumerate(self.strings)}
        self.edits = []

    def integer(self, register, value):
        if value not in self.int_ids:
            self.int_ids[value] = len(self.ints)
            self.ints.append(value)
        return "int", register, self.int_ids[value]

    def string(self, register, buffer, length, value):
        raw = value.encode("utf-8")
        if raw not in self.string_ids:
            self.string_ids[raw] = len(self.strings)
            self.strings.append(raw)
        utf16_units = len(value.encode("utf-16-le")) // 2
        return (("string", buffer, self.string_ids[raw]), self.integer(length, utf16_units),
                call(register, 16, buffer, length))  # String.__alloc__ takes a UTF-16 length.

    def function(self, start, end, file, line):
        function = Function(self.data, start, end, (file, line))
        self.edits.append(function)
        return function

    def build(self):
        self.header[1] = len(self.ints)
        self.header[3] = len(self.strings)
        raw_strings = b"".join(s + b"\0" for s in self.strings)
        output = bytearray(self.data[:4] + b"".join(map(encode, self.header)))
        output.extend(pack(f"<{len(self.ints)}i", *self.ints))
        output.extend(self.floats)
        output.extend(pack("<I", len(raw_strings)) + raw_strings)
        output.extend(b"".join(encode(len(s)) for s in self.strings))
        previous = self.pool_end
        for function in sorted(self.edits, key=lambda entry: entry.start):
            if function.start < previous:
                raise ValueError("Overlapping HashLink edits.")
            output.extend(self.data[previous:function.start])
            output.extend(function.assemble())
            previous = function.end
        output.extend(self.data[previous:])
        return bytes(output)
