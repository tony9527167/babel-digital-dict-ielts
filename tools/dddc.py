"""Compact v1 binary layout shared by the writer and reader."""

import struct

MAGIC = b"DDDC"
VERSION = 1
COMPRESSION_NONE = 0

# Little-endian: magic followed by nine uint32 fields (40 bytes total).
HEADER = struct.Struct("<4s9I")
SEARCH_RECORD = struct.Struct("<3I")  # key offset, key size, entry ID
ENTRY_RECORD = struct.Struct("<2I")  # entry offset, entry size
MAX_FILE_SIZE_IN_BYTES = 2**32 - 1
