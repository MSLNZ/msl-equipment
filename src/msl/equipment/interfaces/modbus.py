"""Base class for the Modbus protocol (specification v1.1b3)."""

# cSpell: ignore HHHB HHHHB unpackbits hexlify unhexlify
from __future__ import annotations

import re
import sys
from binascii import hexlify, unhexlify
from enum import Enum
from struct import pack, unpack
from threading import Lock
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from msl.equipment.schema import Connection, Interface

from .message import MSLConnectionError, MSLTimeoutError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Iterator, Sequence
    from typing import Any, Literal

    from numpy.typing import DTypeLike, NDArray

    from msl.equipment.schema import Equipment

    from .serial import Serial
    from .socket import Socket


REGEX = re.compile(
    r"^MODBUS::((?P<mock>/mock://)|(?P<find>\?::.+?(?=::|$))|(?P<dev>/dev/[^\s:]+)|(?P<com>COM\d+)|(?P<host>[^\s:]+)(::(?P<port>\d+))?)(::(?P<framer>(ASCII|RTU|SOCKET))?)?(?P<udp>::UDP)?$",
    flags=re.IGNORECASE,
)


class Modbus(Interface, regex=REGEX):
    """Base class for the Modbus protocol (specification v1.1b3)."""

    def __init__(self, equipment: Equipment) -> None:
        """Base class for the Modbus protocol (specification v1.1b3).

        Args:
            equipment: An [Equipment][] instance.

        A [Connection][msl.equipment.schema.Connection] instance supports the same _properties_
        as either [Serial][msl.equipment.interfaces.serial.Serial] or [Socket][msl.equipment.interfaces.socket.Socket],
        depending on which underlying interface is used for the connection.
        """
        super().__init__(equipment)

        assert equipment.connection is not None  # noqa: S101
        parsed = parse_modbus_address(equipment.connection.address)
        if parsed is None:
            msg = f"Invalid Modbus address {equipment.connection.address!r}"
            raise ValueError(msg)

        self._lock: Lock = Lock()
        self._repr: str = self._str[:-1] + f" at {parsed.address}>"
        self._parsed: ParsedModbusAddress = parsed
        self._connect()

    def _connect(self) -> None:
        assert self.equipment.connection is not None  # noqa: S101
        c = Connection(self._parsed.address, properties=self.equipment.connection.properties)
        try:
            interface: Serial | Socket = c.connect()
        except (MSLConnectionError, MSLTimeoutError) as e:
            raise MSLConnectionError(self, e.message) from None

        interface._str = self._str  # noqa: SLF001
        interface._repr = self._repr  # noqa: SLF001
        interface.read_termination = None
        interface.write_termination = None

        self._framer: Framer
        if self._parsed.framer == FramerType.SOCKET:
            self._framer = SocketFramer(interface)
        elif self._parsed.framer == FramerType.RTU:
            self._framer = RTUFramer(interface)
        else:
            interface.read_termination = b"\n"
            self._framer = ASCIIFramer(interface)

    def _check_function_code(self, function_code: int, mr: ModbusResponse | ModbusIdentification) -> None:
        if mr.function_code != function_code:
            msg = f"Received unexpected Modbus function code 0x{mr.function_code:02X}, expected 0x{function_code:02X}"
            raise MSLConnectionError(self._framer.interface, msg)

    def disconnect(self) -> None:  # pyright: ignore[reportImplicitOverride]
        """Disconnect from the Modbus equipment."""
        if hasattr(self, "_framer"):
            self._framer.disconnect()
            super().disconnect()

    @property
    def interface(self) -> Serial | Socket:
        """[Serial][] | [Socket][] &mdash; Returns the underlying communication interface instance."""
        return self._framer.interface

    def mask_write_register(
        self, address: int, *, and_mask: int = 65535, or_mask: int = 0, device_id: int = 1
    ) -> ModbusResponse:
        """Mask Write Register (function code `0x016`).

        Modifies the contents of the specified holding-register address using a combination of an AND mask,
        an OR mask and the register's current contents. This method can be used to set or clear individual
        bits in the holding register.

        Args:
            address: Holding-register address. Must be in the range [0, 65535].
            and_mask: The AND bitmask to apply to the register address. Must be in the range [0, 65535].
            or_mask: The OR bitmask to apply to the register address. Must be in the range [0, 65535].
            device_id: Modbus device ID.

        Returns:
            Modbus response. The response data is the result after the masks have been written.
        """
        with self._lock:
            function_code = 0x16
            _ = self.write(function_code, data=pack(">HHH", address, and_mask, or_mask), device_id=device_id)
            device_id, response = self.read(10)
            mr = ModbusResponse(device_id, response[0], response[1:])
            self._check_function_code(function_code, mr)
            return mr

    def read(self, size: int | None = None) -> tuple[int, bytes]:
        """Read a Modbus message.

        Args:
            size: The number of bytes to read, i.e., the size of the Application Data Unit (ADU).
                Only used with RTU frames. If the third byte in the response message specifies the
                *Byte Count* (e.g., first: *Device ID*, second: *Function Code*, third: *Byte Count*),
                then the `size` parameter does not need to be specified. The `size` parameter is
                ignored for ASCII frames or if using the TCP/UDP interface.

        Returns:
            The Modbus device ID and the Protocol Data Unit of the response, i.e., `(ID, PDU)`.
        """
        device_id, pdu = self._framer.read(size)
        if pdu[0] <= 0x80:  # noqa: PLR2004
            return device_id, pdu

        # Consider handling exception code 5 and 6 differently (i.e., don't raise an error)
        msg = EXCEPTIONS.get(pdu[1], f"Unknown Modbus exception code 0x{pdu[1]:02X}")
        raise MSLConnectionError(self, msg)

    def read_coils(self, address: int, *, count: int = 1, device_id: int = 1) -> ModbusResponse:
        """Read coils (function code `0x01`).

        Args:
            address: Starting register address to read from. Must be in the range [0, 65535].
            count: The number of coils to read. Must be in the range [1, 2000].
            device_id: Modbus device ID.

        Returns:
            Modbus response. Call the [bits][msl.equipment.interfaces.modbus.ModbusResponse.bits]
                method to get the ON/OFF state of each coil.
        """
        if count > 2000:  # noqa: PLR2004
            msg = f"Requesting to read {count} coils, maximum allowed is 2000"
            raise ValueError(msg)

        with self._lock:
            function_code = 0x01
            _ = self.write(function_code, data=pack(">HH", address, count), device_id=device_id)
            device_id, response = self.read()
            mr = ModbusResponse(device_id, response[0], response[2:], count=count)
            self._check_function_code(function_code, mr)
            return mr

    def read_device_identification(
        self, *, code_id: Literal[1, 2, 3, 4] = 1, object_id: int = 0, device_id: int = 1
    ) -> ModbusIdentification:
        """Read device Identification (function code `0x2B`, Modbus Encapsulated Interface type `0x0E`).

        The read device identification interface is modelled as an address space composed
        of a set of addressable data elements. The data elements are called objects and an
        object ID identifies them.

        Args:
            code_id: Read device ID code.

                * `1` &mdash; *Basic*
                * `2` &mdash; *Regular* (also includes *Basic*)
                * `3` &mdash; *Extended* (also includes *Regular*)
                * `4` &mdash; A *specific* identification object

            object_id: The object ID to read.

                * `0` &mdash; Vendor name (*Basic*)
                * `1` &mdash; Product code (*Basic*)
                * `2` &mdash; Major/minor revision (*Basic*)
                * `3` &mdash; Vendor url (*Regular*)
                * `4` &mdash; Product name (*Regular*)
                * `5` &mdash; Model name (*Regular*)
                * `6` &mdash; User application name (*Regular*)
                * `7` to `127` &mdash; Reserved for future use
                * `128` to `255` &mdash; Device dependant (*Extended*)

            device_id: Modbus device ID.

        Returns:
            Modbus device identification.
        """
        with self._lock:
            function_code = 0x2B
            _ = self.write(function_code, data=pack(">BBB", 0x0E, code_id, object_id), device_id=device_id)
            identification = ModbusIdentification(*self.read())
            self._check_function_code(function_code, identification)
            return identification

    def read_discrete_inputs(self, address: int, *, count: int = 1, device_id: int = 1) -> ModbusResponse:
        """Read discrete inputs (function code `0x02`).

        Args:
            address: Starting register address to read from. Must be in the range [0, 65535].
            count: The number of discrete inputs to read. Must be in the range [1, 2000].
            device_id: Modbus device ID.

        Returns:
            Modbus response. Call the [bits][msl.equipment.interfaces.modbus.ModbusResponse.bits]
                method to get the ON/OFF state of each discrete input.
        """
        if count > 2000:  # noqa: PLR2004
            msg = f"Requesting to read {count} discrete inputs, maximum allowed is 2000"
            raise ValueError(msg)

        with self._lock:
            function_code = 0x02
            _ = self.write(function_code, data=pack(">HH", address, count), device_id=device_id)
            device_id, response = self.read()
            mr = ModbusResponse(device_id, response[0], response[2:], count=count)
            self._check_function_code(function_code, mr)
            return mr

    def read_exception_status(self, *, device_id: int = 1) -> ModbusResponse:
        """Read exception status (function code `0x07`).

        Args:
            device_id: Modbus device ID.

        Returns:
            Modbus response. Call the [bits][msl.equipment.interfaces.modbus.ModbusResponse.bits]
                method to get the state of each exception-status bit.
        """
        with self._lock:
            function_code = 0x07
            _ = self.write(function_code, device_id=device_id)
            device_id, response = self.read(5)
            mr = ModbusResponse(device_id, response[0], data=response[1:], count=8)
            self._check_function_code(function_code, mr)
            return mr

    def read_holding_registers(self, address: int, *, count: int = 1, device_id: int = 1) -> ModbusResponse:
        """Read holding registers (function code `0x03`).

        Args:
            address: Starting register address to read from. Must be in the range [0, 65535].
            count: The number of 16-bit registers to read. Must be in the range [1, 125].
            device_id: Modbus device ID.

        Returns:
            Modbus response.
        """
        if count > 125:  # noqa: PLR2004
            msg = f"Requesting to read {count} holding registers, maximum allowed is 125"
            raise ValueError(msg)

        with self._lock:
            function_code = 0x03
            _ = self.write(function_code, data=pack(">HH", address, count), device_id=device_id)
            device_id, response = self.read()
            mr = ModbusResponse(device_id, response[0], response[2:], count=count)
            self._check_function_code(function_code, mr)
            return mr

    def read_input_registers(self, address: int, *, count: int = 1, device_id: int = 1) -> ModbusResponse:
        """Read input registers (function code `0x04`).

        Args:
            address: Starting register address to read from. Must be in the range [0, 65535].
            count: The number of 16-bit registers to read. Must be in the range [1, 125].
            device_id: Modbus device ID.

        Returns:
            Modbus response.
        """
        if count > 125:  # noqa: PLR2004
            msg = f"Requesting to read {count} input registers, maximum allowed is 125"
            raise ValueError(msg)

        with self._lock:
            function_code = 0x04
            _ = self.write(function_code, data=pack(">HH", address, count), device_id=device_id)
            device_id, response = self.read()
            mr = ModbusResponse(device_id, response[0], response[2:], count=count)
            self._check_function_code(function_code, mr)
            return mr

    def read_write_registers(
        self,
        *,
        read_address: int = 0,
        read_count: int = 0,
        write_address: int = 0,
        address: int | None = None,
        values: int | Sequence[int] | NDArray[np.uint16] | None = None,
        device_id: int = 1,
    ) -> ModbusResponse:
        """Read/Write registers (function code `0x17`).

        Performs a combination of one read operation and one write operation in a single Modbus transaction.
        The write operation is performed before the read operation.

        Args:
            read_address: Starting holding-register address to read from. Must be in the range [0, 65535].
            read_count: The number of 16-bit registers to read. Must be in the range [1, 125].
            write_address: Starting holding-register address to write to. Must be in the range [0, 65535].
            address: Use as both the read and write address. Must be in the range [0, 65535].
            values: A single value to write or a sequence of values to write. The maximum sequence
                length is 121. Each value must be in the range [0, 65535]. See also
                [to_register_values][msl.equipment.interfaces.modbus.Modbus.to_register_values].
            device_id: Modbus device ID.

        Returns:
            Modbus response.
        """
        if read_count > 125:  # noqa: PLR2004
            msg = f"Requesting to read {read_count} holding registers, maximum allowed is 125"
            raise ValueError(msg)

        if values is None:
            values = []
        elif isinstance(values, int):
            values = [values]

        n = len(values)
        if n > 121:  # noqa: PLR2004
            msg = f"Too many values, {n}, to write to the Modbus registers, must be <= 121"
            raise ValueError(msg)

        if isinstance(values, np.ndarray):
            if values.dtype.str != ">u2":
                msg = f"numpy array must have a dtype of '>u2', got {values.dtype.str!r}"
                raise ValueError(msg)
            data = values.tobytes()
        elif n == 0:
            data = b""
        else:
            data = pack(f">{n}H", *values)

        if address is not None:
            read_address = address
            write_address = address

        with self._lock:
            function_code = 0x17
            _ = self.write(
                function_code,
                data=pack(">HHHHB", read_address, read_count, write_address, n, 2 * n) + data,
                device_id=device_id,
            )
            device_id, response = self.read()
            mr = ModbusResponse(device_id, response[0], data=response[2:], count=read_count)
            self._check_function_code(function_code, mr)
            return mr

    def reconnect(self, max_attempts: int = 1) -> None:
        """Reconnect to the Modbus equipment.

        Args:
            max_attempts: The maximum number of attempts to try to reconnect with the equipment.
                If &le; 0, keep trying until a connection is successful. If the maximum number
                of attempts has been reached then an exception is raised.
        """
        self._framer.disconnect()

        attempt = 0
        while True:
            attempt += 1
            try:
                return self._connect()
            except (MSLConnectionError, MSLTimeoutError):
                if 0 < max_attempts <= attempt:
                    raise

    @staticmethod
    def to_register_values(
        data: float | Sequence[float] | NDArray[np.number], dtype: DTypeLike = np.uint16
    ) -> NDArray[np.uint16]:
        """Convert a value or a sequence of values to an unsigned, big-endian, 16-bit integer array.

        Args:
            data: The value(s) to convert. If a numpy array, the data type must be the same that the
                Modbus register address(es) require the value(s) to be in.
            dtype: The numpy data type to use to initially create a numpy array. This should be the
                same data type that the Modbus register address(es) require the value(s) to be in.
                Only used if `value` is not already a numpy array.

        Returns:
            An array that can be passed to [write_registers][msl.equipment.interfaces.modbus.Modbus.write_registers]
                or [read_write_registers][msl.equipment.interfaces.modbus.Modbus.read_write_registers].
        """
        if isinstance(data, (float, int)):
            data = [data]

        dtype = data.dtype if isinstance(data, np.ndarray) else np.dtype(dtype)  # pyright: ignore[reportUnknownVariableType]
        return np.asarray(data, dtype=dtype.newbyteorder(">")).view(">u2")

    def write(self, function_code: int, *, data: bytes | None = None, device_id: int = 1) -> int:
        """Write a Modbus message.

        Args:
            function_code: Modbus function code.
            data: The data associated with the `function_code`.
            device_id: Modbus device ID.

        Returns:
            The number of bytes written.
        """
        return self._framer.write(device_id, function_code.to_bytes(1, "big") + (data or b""))

    def write_coil(self, address: int, value: bool, *, device_id: int = 1) -> ModbusResponse:  # noqa: FBT001
        """Write single coil (function code `0x05`).

        Args:
            address: Register address to write to. Must be in the range [0, 65535].
            value: Boolean to write. Sets the ON/OFF state of a single coil in the device.
            device_id: Modbus device ID.

        Returns:
            An echo of the request, after the register contents have been written.
        """
        with self._lock:
            function_code = 0x05
            _ = self.write(function_code, data=pack(">HH", address, 0xFF00 if value else 0x0000), device_id=device_id)
            device_id, response = self.read(8)
            mr = ModbusResponse(device_id, response[0], response[1:])
            self._check_function_code(function_code, mr)
            return mr

    def write_coils(
        self, address: int, values: Sequence[bool] | NDArray[np.bool], *, device_id: int = 1
    ) -> ModbusResponse:
        """Write multiple coils (function code `0x0F`).

        Args:
            address: Starting register address to write to. Must be in the range [0, 65535].
            values: A sequence of booleans to write. Sets the ON/OFF state of multiple coils
                in the device. The maximum sequence length is 1968.
            device_id: Modbus device ID.

        Returns:
            The response. The [data][msl.equipment.interfaces.modbus.ModbusResponse.data] attribute is
                composed of the starting register address and the number of registers that were written to.
        """
        n = len(values)
        if n > 1968:  # noqa: PLR2004
            msg = f"Too many values, {n}, to write to the Modbus coils, must be <= 1968"
            raise ValueError(msg)

        data = np.packbits(np.asarray(values, dtype=bool), bitorder="little").tobytes()
        data = pack(">HHB", address, n, len(data)) + data

        with self._lock:
            function_code = 0x0F
            _ = self.write(function_code, data=data, device_id=device_id)
            device_id, response = self.read(8)
            mr = ModbusResponse(device_id, response[0], response[1:])
            self._check_function_code(function_code, mr)
            return mr

    def write_register(self, address: int, value: int, *, device_id: int = 1) -> ModbusResponse:
        """Write a single holding-register value (function code `0x06`).

        Args:
            address: Register address to write to. Must be in the range [0, 65535].
            value: Value to write. Must be in the range [0, 65535].
            device_id: Modbus device ID.

        Returns:
            An echo of the request, after the register contents have been written.
        """
        with self._lock:
            function_code = 0x06
            _ = self.write(function_code, data=pack(">HH", address, value), device_id=device_id)
            device_id, response = self.read(8)
            mr = ModbusResponse(device_id, response[0], response[1:])
            self._check_function_code(function_code, mr)
            return mr

    def write_registers(
        self, address: int, values: Sequence[int] | NDArray[np.uint16], *, device_id: int = 1
    ) -> ModbusResponse:
        """Write to a contiguous block of holding registers (function code `0x10`).

        Args:
            address: Starting register address to write to. Must be in the range [0, 65535].
            values: A sequence of values to write. The maximum sequence length is 123.
                Each value must be in the range [0, 65535]. See also
                [to_register_values][msl.equipment.interfaces.modbus.Modbus.to_register_values].
            device_id: Modbus device ID.

        Returns:
            The response. The [data][msl.equipment.interfaces.modbus.ModbusResponse.data] attribute is
                composed of the starting register address and the number of registers that were written to.
        """
        n = len(values)
        if n > 123:  # noqa: PLR2004
            msg = f"Too many values, {n}, to write to the Modbus registers, must be <= 123"
            raise ValueError(msg)

        if isinstance(values, np.ndarray):
            if values.dtype.str != ">u2":
                msg = f"numpy array must have a dtype of '>u2', got {values.dtype.str!r}"
                raise ValueError(msg)
            data = pack(">HHB", address, n, 2 * n) + values.tobytes()
        else:
            data = pack(f">HHB{n}H", address, n, 2 * n, *values)

        with self._lock:
            function_code = 0x010
            _ = self.write(function_code, data=data, device_id=device_id)
            device_id, response = self.read(8)
            mr = ModbusResponse(device_id, response[0], response[1:])
            self._check_function_code(function_code, mr)
            return mr

    @property
    def timeout(self) -> float | None:
        """The timeout, in seconds, for [read][msl.equipment.interfaces.modbus.Modbus.read]
        and [write][msl.equipment.interfaces.modbus.Modbus.write] operations.

        A value &lt;0 will set the timeout to be `None` (blocking mode).
        """  # noqa: D205
        return self._framer.timeout

    @timeout.setter
    def timeout(self, value: float | None) -> None:
        self._framer.timeout = value


class ModbusResponse:
    """Modbus response."""

    def __init__(self, device_id: int, function_code: int, data: bytes, count: int | None = None) -> None:
        """Modbus response.

        Do not instantiate directly. This class is returned by most [Modbus][msl.equipment.interfaces.modbus.Modbus]
        methods.

        **_Examples_**:

        <!--
        >>> import numpy
        >>> if tuple(map(int, numpy.__version__.split(".")))[0] < 2:
        ...     import pytest
        ...     pytest.skip("numpy too old, prints dtype='uint16'")
        >>> device = Connection("Modbus::/mock://").connect()
        >>> device._framer.interface.serial.add_response(bytes([1, 3, 8, 3, 232, 0, 16, 203, 132, 16, 229, 206, 73]))
        >>> device._framer.interface.serial.add_response(bytes([1, 4, 4, 65, 172, 0, 0, 47, 153]))
        >>> device._framer.interface.serial.add_response(bytes([1, 1, 1, 98, 208, 97]))

        -->

        ```pycon
        >>> mr = device.read_holding_registers(1, count=4)
        >>> mr.array("uint16")
        array([ 1000,    16, 52100,  4325], dtype='>u2')

        >>> mr = device.read_input_registers(780, count=2)
        >>> mr.float32()
        21.5

        >>> mr = device.read_coils(1250, count=6)
        >>> mr.bits()
        array([False,  True, False, False, False,  True])

        ```

        """
        self.count: int | None = count
        """[int][] &mdash; The number of registers/coils that were requested to read."""

        self.device_id: int = device_id
        """[int][] &mdash; Modbus device ID."""

        self.function_code: int = function_code
        """[int][] &mdash; Modbus function code."""

        self.data: bytes = data
        """[bytes][] &mdash; Modbus data."""

    def __repr__(self) -> str:  # pyright: ignore[reportImplicitOverride]
        """Returns the string representation."""
        return (
            f"{self.__class__.__name__}(device_id={self.device_id}, "
            f"function_code=0x{self.function_code:02X}, data={self.data!r})"
        )

    def array(self, dtype: DTypeLike) -> NDArray[Any]:
        """[numpy.ndarray][] &mdash; Returns the register data as a [numpy.ndarray][] of the specified `dtype`."""
        buffer = np.frombuffer(self.data, dtype=">u2")

        if isinstance(dtype, type) or (isinstance(dtype, str) and dtype[0] not in "<>=|"):
            dt = np.dtype(dtype).newbyteorder(">")  # force big endian  # pyright: ignore[reportUnknownVariableType]
        else:
            dt = np.dtype(dtype)

        if (dt.byteorder == "<") or (dt.byteorder == "=" and sys.byteorder == "little"):
            buffer = buffer.byteswap()

        return buffer.view(dt)  # pyright: ignore[reportUnknownArgumentType]

    def bits(self, bit_order: Literal["big", "little"] = "little") -> NDArray[np.bool]:
        """[numpy.ndarray][] &mdash; Returns the states of the register bits for the specified `bit_order`."""
        data = np.frombuffer(self.data, dtype=np.uint8)
        return np.unpackbits(data, count=self.count, bitorder=bit_order).astype(bool)

    def decode(self, encoding: str = "utf-8") -> str:
        """[str][] &mdash; Returns the decoded response data using the `encoding` codec."""
        return self.data.decode(encoding)

    def float32(self, byte_order: Literal["big", "little"] = "big") -> float:
        """[float][] &mdash; Returns the register data as a 32-bit, floating-point number for the specified `byte_order`."""  # noqa: E501
        data = self.data if byte_order == "big" else self.data[2:] + self.data[:2]
        f32: float = unpack(">f", data)[0]
        return f32

    def float64(self, byte_order: Literal["big", "little"] = "big") -> float:
        """[float][] &mdash; Returns the register data as a 64-bit, floating-point number for the specified `byte_order`."""  # noqa: E501
        data = self.data if byte_order == "big" else self.data[6:] + self.data[4:6] + self.data[2:4] + self.data[:2]
        f64: float = unpack(">d", data)[0]
        return f64

    def int16(self) -> int:
        """[int][] &mdash; Returns the register data as a signed, 16-bit integer."""
        i16: int = unpack(">h", self.data)[0]
        return i16

    def int32(self, byte_order: Literal["big", "little"] = "big") -> int:
        """[int][] &mdash; Returns the register data as a signed, 32-bit integer for the specified `byte_order`."""
        data = self.data if byte_order == "big" else self.data[2:] + self.data[:2]
        i32: int = unpack(">i", data)[0]
        return i32

    def int64(self, byte_order: Literal["big", "little"] = "big") -> int:
        """[int][] &mdash; Returns the register data as a signed, 64-bit integer for the specified `byte_order`."""
        data = self.data if byte_order == "big" else self.data[6:] + self.data[4:6] + self.data[2:4] + self.data[:2]
        i64: int = unpack(">q", data)[0]
        return i64

    def uint16(self) -> int:
        """[int][] &mdash; Returns the register data as an unsigned, 16-bit integer."""
        u16: int = unpack(">H", self.data)[0]
        return u16

    def uint32(self, byte_order: Literal["big", "little"] = "big") -> int:
        """[int][] &mdash; Returns the register data as an unsigned, 32-bit integer for the specified `byte_order`."""
        data = self.data if byte_order == "big" else self.data[2:] + self.data[:2]
        u32: int = unpack(">I", data)[0]
        return u32

    def uint64(self, byte_order: Literal["big", "little"] = "big") -> int:
        """[int][] &mdash; Returns the register data as an unsigned, 64-bit integer for the specified `byte_order`."""
        data = self.data if byte_order == "big" else self.data[6:] + self.data[4:6] + self.data[2:4] + self.data[:2]
        u64: int = unpack(">Q", data)[0]
        return u64

    def unpack(self, format: str) -> tuple[Any, ...]:  # noqa: A002
        """[tuple][] &mdash; Returns a tuple containing the register data unpacked according to the `format` string.

        See [Byte Order, Size, and Alignment][struct-alignment] and [Format Characters][format-characters]
        for more details about the `format` parameter. Modbus data is typically in big-endian byte order.
        """
        return unpack(format, self.data)


class ModbusObject(NamedTuple):
    """Modbus device-identification object."""

    id: int
    """[int][] &mdash; The device-identification object ID."""

    value: bytes
    """[bytes][] &mdash; The value associated with the device-identification object ID."""


class ModbusIdentification:
    """Modbus device identification."""

    def __init__(self, device_id: int, response: bytes) -> None:
        r"""Modbus device identification.

        Do not instantiate directly. This class is returned by the
        [read_device_identification][msl.equipment.interfaces.modbus.Modbus.read_device_identification] method.

        **_Examples_**:

        <!--
        >>> from msl.equipment.interfaces.modbus import ModbusIdentification
        >>> identification = ModbusIdentification(1, b"\x2b\x0e\x01\x83\x00\x00\x03\x00\x03MSL\x01\x02NZ\x02\x045.16")

        -->

        ```pycon
        >>> identification
        ModbusIdentification(code_id=1, conformity=0x83, more_follows=False, next_object_id=0, ids=[0, 1, 2])

        >>> identification.objects
        [ModbusObject(id=0, value=b'MSL'), ModbusObject(id=1, value=b'NZ'), ModbusObject(id=2, value=b'5.16')]

        >>> for obj in identification:
        ...     print(f"{obj.id}: {obj.value}")
        0: b'MSL'
        1: b'NZ'
        2: b'5.16'

        >>> identification[0]  # object ID = 0, Manufacturer
        b'MSL'

        >>> identification[1]  # object ID = 1, Product code
        b'NZ'

        >>> identification[2]  # object ID = 2, Revision
        b'5.16'

        >>> identification[3]
        Traceback (most recent call last):
        ...
        KeyError: 'A device-identification object with id 3 is not in the Modbus response'

        >>> assert identification.get(3) is None  # returns None instead of raising an error

        ```

        """
        self.function_code: int = response[0]
        """[int][] &mdash; Modbus function code."""

        self.mei_type: int = response[1]
        """[int][] &mdash; Modbus Encapsulated Interface (MEI) type."""

        self.code_id: int = response[2]
        """[int][] &mdash; Read device ID code of the request."""

        self.conformity: int = response[3]
        """[int][] &mdash; Identification conformity level of the device and type of supported access."""

        self.device_id: int = device_id
        """[int][] &mdash; Modbus device ID."""

        self.more_follows: bool = bool(response[4])
        """[bool][] &mdash; Whether the identification data does not fit into a single response and several
        request/response transactions are required."""

        self.next_object_id: int = response[5]
        """[int][] &mdash; If [more_follows][msl.equipment.interfaces.modbus.ModbusIdentification.more_follows]
        is `True`, the identification of the next object to be asked."""

        self.objects: list[ModbusObject] = []
        """[list][][[ModbusObject][msl.equipment.interfaces.modbus.ModbusObject]] &mdash; The
        device-identification objects."""

        offset = 7
        while offset < len(response):
            oid, length = response[offset : offset + 2]
            value = response[offset + 2 : offset + 2 + length]
            self.objects.append(ModbusObject(id=oid, value=value))
            offset += 2 + length

    def __getitem__(self, object_id: int) -> bytes:
        """Returns the corresponding value for a device-identification object."""
        value = self.get(object_id)
        if value is not None:
            return value

        msg = f"A device-identification object with id {object_id} is not in the Modbus response"
        raise KeyError(msg)

    def __len__(self) -> int:
        """Returns the number of objects."""
        return len(self.objects)

    def __iter__(self) -> Iterator[ModbusObject]:
        """Returns an iterator of ModbusObject's."""
        return iter(self.objects)

    def __repr__(self) -> str:  # pyright: ignore[reportImplicitOverride]
        """Returns the string representation."""
        ids = [o.id for o in self]
        return (
            f"{self.__class__.__name__}(code_id={self.code_id}, conformity=0x{self.conformity:02X}, "
            f"more_follows={self.more_follows}, next_object_id={self.next_object_id}, ids={ids})"
        )

    def get(self, object_id: int) -> bytes | None:
        """Get the value of an object ID.

        Args:
            object_id: The ID of a device-identification object.

        Returns:
            The corresponding value or `None` if a device-identification object with id `object_id`
                is not in the Modbus response.
        """
        for o in self:
            if o.id == object_id:
                return o.value
        return None


# Exception codes 0x05 and 0x06 do not represent Modbus errors that should be raised, but treat them as such for now
EXCEPTIONS: dict[int, str] = {
    0x01: "Modbus function code is not supported",
    0x02: "Invalid Modbus register address requested",
    0x03: "The structure of the Modbus request message is invalid",
    0x04: "An unrecoverable error occurred while the Modbus device was attempting to perform the requested action",
    0x05: (
        "The Modbus device has accepted the request and is processing it, but it may take a long time to process "
        "(this is not an error but Get Comm Event Counter, function code 0x0B, has not been implemented yet)"
    ),
    0x06: "The Modbus device is busy processing a previous request",
    0x08: "Parity error in the memory of a Modbus device",
    0x0A: "The Modbus gateway is misconfigured or overloaded",
    0x0B: "The Modbus device is not present on the network",
}


class FramerType(Enum):
    """How to frame Modbus messages."""

    # REGEX must support every member name
    ASCII = "ascii"
    RTU = "rtu"
    SOCKET = "socket"


class Framer:
    """Generic class to write/read a Modbus frame."""

    def __init__(self, interface: Serial | Socket) -> None:
        """Generic class to write/read a Modbus frame.

        Args:
            interface: The underlying interface.
        """
        self.interface: Serial | Socket = interface

    def disconnect(self) -> None:
        """Disconnect from the underlying interface."""
        self.interface.disconnect()

    def read(self, size: int | None = None) -> tuple[int, bytes]:  # pyright: ignore[reportUnusedParameter]
        """Read a framed Modbus message.

        Args:
            size: The number of bytes to read. Only required for the RTU framer.

        Returns:
            The device ID and the Protocol Data Unit of the response, e.g., `(ID, PDU)`.
        """
        raise NotImplementedError  # pragma: no cover

    def write(self, device_id: int, pdu: bytes) -> int:  # pyright: ignore[reportUnusedParameter]
        """Write a framed Modbus message.

        Args:
            device_id: Modbus device ID.
            pdu: Modbus Protocol Data Unit of the request.

        Returns:
            The number of bytes written.
        """
        raise NotImplementedError  # pragma: no cover

    @property
    def timeout(self) -> float | None:
        """The timeout, in seconds, for read and write operations."""
        return self.interface.timeout

    @timeout.setter
    def timeout(self, value: float | None) -> None:
        self.interface.timeout = value


class SocketFramer(Framer):
    """Modbus TCP/UDP framer."""

    def __init__(self, interface: Serial | Socket) -> None:
        """Modbus framer for a socket."""
        super().__init__(interface)
        self.transaction_id: int = 0

    def read(self, size: int | None = None) -> tuple[int, bytes]:  # pyright: ignore[reportImplicitOverride]  # noqa: ARG002
        """Read a framed Modbus message.

        Args:
            size: Ignored.

        Returns:
            The device ID and the Protocol Data Unit of the response, e.g., `(ID, PDU)`.
        """
        header = self.interface.read(size=7, decode=False)
        tid, _, remaining, device_id = unpack(">HHHB", header)
        response = self.interface.read(size=remaining - 1, decode=False)  # read entire Frame, even if there is an error
        if tid != self.transaction_id:
            msg = f"Received unexpected Modbus transaction ID {tid}, expected {self.transaction_id}"
            raise MSLConnectionError(self.interface, msg)
        return device_id, response

    def write(self, device_id: int, pdu: bytes) -> int:  # pyright: ignore[reportImplicitOverride]
        """Write a framed Modbus message.

        Args:
            device_id: Modbus device ID.
            pdu: Modbus Protocol Data Unit of the request.

        Returns:
            The number of bytes written.
        """
        self.transaction_id += 1
        if self.transaction_id > 65535:  # noqa: PLR2004
            self.transaction_id = 1

        # Protocol ID = 0
        msg = pack(">HHHB", self.transaction_id, 0, len(pdu) + 1, device_id) + pdu
        return self.interface.write(msg)


class RTUFramer(Framer):
    """Modbus RTU framer."""

    crc_table: list[int] | None = None

    @staticmethod
    def generate_crc_table() -> list[int]:
        """Generate the CRC table and store it as the class attribute."""
        table: list[int] = []
        for byte in range(256):
            crc = 0
            for _ in range(8):
                if (byte ^ crc) & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
                byte >>= 1  # noqa: PLW2901
            table.append(crc)
        return table

    @staticmethod
    def calculate_crc(payload: bytes) -> bytes:
        """Calculate the CRC value of an RTU payload."""
        if RTUFramer.crc_table is None:
            RTUFramer.crc_table = RTUFramer.generate_crc_table()

        crc = 0xFFFF
        for byte in payload:
            idx = RTUFramer.crc_table[(crc ^ byte) & 0xFF]
            crc = ((crc >> 8) & 0xFF) ^ idx

        return crc.to_bytes(2, "little")

    def read(self, size: int | None = None) -> tuple[int, bytes]:  # pyright: ignore[reportImplicitOverride]
        """Read a framed Modbus message.

        Args:
            size: The number of bytes to read.

        Returns:
            The device ID and the Protocol Data Unit of the response, e.g., `(ID, PDU)`.
        """
        device_id, function_code, byte3 = self.interface.read(size=3, decode=False)
        pdu = bytearray([function_code, byte3])

        if function_code > 0x80:  # noqa: PLR2004
            crc = self.interface.read(size=2, decode=False)
        elif function_code == 0x2B and byte3 == 0x0E:  # read_device_identification  # noqa: PLR2004
            pdu.extend(self.interface.read(size=5, decode=False))
            for _ in range(pdu[6]):
                id_length = self.interface.read(size=2, decode=False)
                pdu.extend(id_length)
                pdu.extend(self.interface.read(size=id_length[1], decode=False))
            crc = self.interface.read(size=2, decode=False)
        else:
            size = byte3 + 2 if size is None else size - 3
            remainder = self.interface.read(size=size, decode=False)
            pdu.extend(remainder[:-2])
            crc = remainder[-2:]

        payload = bytes(pdu)
        expected_crc = self.calculate_crc(device_id.to_bytes(1, "big") + payload)
        if expected_crc != crc:
            msg = f"Received unexpected Modbus CRC value 0x{crc.hex()}, expected 0x{expected_crc.hex()}"
            raise MSLConnectionError(self.interface, msg)
        return device_id, payload

    def write(self, device_id: int, pdu: bytes) -> int:  # pyright: ignore[reportImplicitOverride]
        """Write a framed Modbus message.

        Args:
            device_id: Modbus device ID.
            pdu: Modbus Protocol Data Unit of the request.

        Returns:
            The number of bytes written.
        """
        payload = device_id.to_bytes(1, "big") + pdu
        return self.interface.write(payload + self.calculate_crc(payload))


class ASCIIFramer(Framer):
    """Modbus ASCII framer."""

    @staticmethod
    def calculate_lrc(payload: bytes) -> int:
        """Calculate the LRC value of an ASCII payload."""
        return ((sum(payload) ^ 0xFF) + 1) & 0xFF

    def read(self, size: int | None = None) -> tuple[int, bytes]:  # pyright: ignore[reportImplicitOverride]  # noqa: ARG002
        """Read a framed Modbus message.

        Args:
            size: Ignored.

        Returns:
            The device ID and the Protocol Data Unit of the response, e.g., `(ID, PDU)`.
        """
        response = self.interface.read(decode=False)
        if response[0] != 0x3A:  # noqa: PLR2004
            msg = f"Received unexpected start of Modbus ASCII frame value 0x{response[0]:02X}, expected 0x3A"
            raise MSLConnectionError(self.interface, msg)

        response = unhexlify(response[1:-2])
        expected_lrc = self.calculate_lrc(response[:-1])
        if expected_lrc != response[-1]:
            msg = f"Received unexpected Modbus LRC value {response[-1]}, expected {expected_lrc}"
            raise MSLConnectionError(self.interface, msg)

        return response[0], response[1:-1]

    def write(self, device_id: int, pdu: bytes) -> int:  # pyright: ignore[reportImplicitOverride]
        """Write a framed Modbus message.

        Args:
            device_id: Modbus device ID.
            pdu: Modbus Protocol Data Unit of the request.

        Returns:
            The number of bytes written.
        """
        lrc = self.calculate_lrc(device_id.to_bytes(1, "big") + pdu)
        msg = b":" + f"{device_id:02X}".encode() + hexlify(pdu).upper() + f"{lrc:02X}".encode() + b"\r\n"
        return self.interface.write(msg)


class ParsedModbusAddress(NamedTuple):
    """The parsed result of a VISA-style address for the Modbus interface.

    Args:
        address: The VISA-style address to use for the Serial or Socket interface.
        framer: ASCII, RTU or SOCKET framer.
    """

    address: str
    framer: FramerType


def parse_modbus_address(address: str) -> ParsedModbusAddress | None:
    """Get the serial/socket address and the framer type.

    Args:
        address: The VISA-style address to use for the connection.

    Returns:
        The parsed address or `None` if `address` is not valid for the Modbus interface.
    """
    match = REGEX.match(address)
    if match is None:
        return None

    if match["dev"]:
        address = "ASRL" + match["dev"]
    elif match["com"]:
        address = match["com"]
    elif match["mock"]:
        address = "ASRL" + match["mock"]
    elif match["find"]:
        prefix = "COM" if sys.platform == "win32" else "ASRL"
        address = prefix + match["find"]
    else:
        protocol = "UDP" if match["udp"] else "TCP"
        address = f"{protocol}::{match['host']}::{match['port'] or '502'}"

    if match["framer"]:
        framer = FramerType[match["framer"].upper()]  # REGEX forces a supported value
    elif address.startswith(("TCP", "UDP")):
        framer = FramerType.SOCKET
    else:
        framer = FramerType.RTU

    return ParsedModbusAddress(address=address, framer=framer)


class ModbusDevice(NamedTuple):
    """A Modbus device on the network."""

    description: str
    addresses: list[str]


def find_modbus(
    *,
    ip: Sequence[str] | None = None,
    port: int = 502,
    timeout: float = 1,
) -> dict[str, ModbusDevice]:
    """Find all Modbus devices that are on the network.

    Args:
        ip: The IP address(es) on the local computer to use to search for
            Modbus devices. If not specified, uses all network interfaces.
        port: The port number of the Modbus protocol.
        timeout: The maximum number of seconds to wait for a reply.

    Returns:
        The Modbus devices that were found.
    """
    import asyncio  # noqa: PLC0415

    from msl.equipment.utils import ipv4_addresses, logger  # noqa: PLC0415

    all_ips = ipv4_addresses() if not ip else set(ip)
    logger.debug("Broadcasting for Modbus devices: %s", all_ips)

    async def find_single(host: tuple[int, ...]) -> None:
        """Asynchronously find a single Modbus device."""
        host_str = "{}.{}.{}.{}".format(*host)
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host_str, port), timeout=timeout)
        except (OSError, asyncio.TimeoutError):
            return

        # Read device identification, device id 1, read code id 1, object id 0
        writer.write(b"\x00\x01\x00\x00\x00\x05\x01\x2b\x0e\x01\x00")
        await writer.drain()

        try:
            header = await asyncio.wait_for(reader.read(n=7), timeout=timeout)
            _, _, remaining, _ = unpack(">HHHB", header)
            response = await asyncio.wait_for(reader.read(n=remaining - 1), timeout=timeout)
        except (OSError, asyncio.TimeoutError):
            response = b"\xab\x01"  # set a reply with function code 0x2b not supported
        finally:
            writer.close()
            await writer.wait_closed()

        description = "Device identification not available"
        if response[0] < 0x80:  # noqa: PLR2004
            try:
                mi = ModbusIdentification(1, response)
                description = ", ".join(obj.value.decode("utf-8") for obj in mi)
            except (IndexError, UnicodeDecodeError):
                description = "Device identification contains invalid data"

        devices[host] = ModbusDevice(description=description, addresses=[f"Modbus::{host_str}"])

    async def find_all() -> None:
        """Asynchronously find all Modbus devices."""
        tasks: list[Awaitable[None]] = []
        for item in all_ips:
            splitted = item.split(".")
            a, b, c = map(int, (item for item in splitted[:3]))
            tasks.extend([find_single((a, b, c, d)) for d in range(1, 255)])
        _ = await asyncio.gather(*tasks)

    devices: dict[tuple[int, ...], ModbusDevice] = {}
    asyncio.run(find_all())
    return {".".join(str(v) for v in k): devices[k] for k in sorted(devices)}
