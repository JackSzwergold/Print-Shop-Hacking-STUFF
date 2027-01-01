#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This script will open an Atari 8-bit ATR file containing 
Broderbund Print Shop data. The Print Shop disk is organized
in a proprietary format with data stored in particular sectors.

Here is a brief overview of the Print Shop ATR file structure:
1. Each sector is 128 bytes. Sectors are numbered starting from 1.
   The first 16 bytes of the ATR file are a header.
2. At sector 0x169 is a signature "PRINT SHOP:CLK" which indicates
   this is a Print Shop data disk.
3. Starting at sector 0x16A, there is a series of file entries.
4. Each file entry consists of a 32 byte record with the following structure:
   a. 16 bytes for the file name (fixed width, right-padded with spaces).
      Some filename prefixes can indicate the type of data:
      - "BO." for border data.
      - "FO." for font data.
      - otherwise, it is usually an 88x52 image.
   b. 2 bytes for the sector number where the file starts (little-endian).
   c. 1 byte that I don't know the purpose of (usually 0x00).
   d. 1 byte indicating the image width in pixels (8-bits per pixel). 
      (image width in bytes is width // 8)
      For 88x52 images, this is usually 0x58 (88 in decimal) (8 bytes).
   e. 2 bytes indicating the size in bytes of the image data (little-endian).
   f. 10 remaining bytes are unused or I don't know their purpose.
5. File entries continue until a file entry begins with a null byte (0x00),
6. The image data begins at the sector number found in the file entry.
   However the last 2 bytes of each sector's are used to point to the next sector
   containing image data.
   A "next sector" value of 0x0000 indicates the last sector containing image data.
7. The 88x52 image data is stored in a format where each byte represents 8 pixels,
   with the bits going from left to right until the image width is reached.
   For example, if the width is 0x58 (88 in decimal), then 11 bytes are needed
   to represent a full row of pixels (88 / 8 = 11).
8. When reading image data from each 128 byte sector, the first 126 bytes
   are used for the image data, and the last 2 bytes point to the next sector
   from which to continue reading data. The last sector will have a next sector
   value of 0x0000, indicating the end of the file.
9. When reading the image data, the number of bytes to read does not include 
   the two next-sector bytes.
 
The following tasks depending on the command line arguments:
1. List the files in the ATR file. --list
2. Extract a specific file by name from raw bytes to a
   .PSF file on the host computer file system. --extract <filename>
3. Extract a specific file by name converting it to a PNG image.
   --extract-png <filename>
"""

# Usage:
# python atr_ps_extract.py <atr_file> --list
# python atr_ps_extract.py <atr_file> --extract <filename>
# python atr_ps_extract.py <atr_file> --extract-png <filename>
import argparse
import struct
import os
import sys
import binascii
import io
from typing import List, Tuple

ATR_HEADER_SIZE = 16  # ATR files have a 16-byte header
ATR_PS_SIGNATURE = b'PRINT SHOP:CLK'
ATR_SECTOR_SIZE = 128
ATR_PS_FILE_ENTRY_SIZE = 32
ATR_PS_SIGNATURE_SECTOR = 0x169
ATR_PS_FILE_ENTRY_SECTOR = 0x16A
ATR_PS_FILE_ENTRY_NAME_SIZE = 16
ATR_PS_FILE_ENTRY_SECTOR_SIZE = 2
ATR_PS_FILE_ENTRY_UNUSED_SIZE = 1
ATR_PS_FILE_ENTRY_WIDTH_SIZE = 1
ATR_PS_FILE_ENTRY_SIZE_SIZE = 2
ATR_PS_FILE_ENTRY_TOTAL_SIZE = (ATR_PS_FILE_ENTRY_NAME_SIZE +
                                ATR_PS_FILE_ENTRY_SECTOR_SIZE +
                                ATR_PS_FILE_ENTRY_UNUSED_SIZE +
                                ATR_PS_FILE_ENTRY_WIDTH_SIZE +
                                ATR_PS_FILE_ENTRY_SIZE_SIZE)

def sector_to_offset(sector: int) -> int:
    """
    Convert a 1-based sector number to a byte offset in the ATR file.
    :param sector: The sector number (1-based).
    :return: The byte offset corresponding to the sector.
    """
    return (sector - 1) * ATR_SECTOR_SIZE + ATR_HEADER_SIZE

def read_atr_file_entries(atr_data: bytes) -> List[Tuple[str, int, int, int]]:
    """
    Read the file entries from the ATR data.
    
    :param atr_data: The raw bytes of the ATR file.
    :return: A list of tuples containing (filename, start_sector, width, size).
    """
    entries = []
    offset = sector_to_offset(ATR_PS_FILE_ENTRY_SECTOR)
    loop_flag = True
    while loop_flag:
        entry_data = atr_data[offset:offset + ATR_PS_FILE_ENTRY_TOTAL_SIZE]

        # Leave loop if entry_data begins with a null byte
        if entry_data[0] == 0x00:
            break
   
        filename = entry_data[0:ATR_PS_FILE_ENTRY_NAME_SIZE].decode('ascii').strip()

        if not filename:
            break  # End of entries

        start_sector = struct.unpack('<H', entry_data[ATR_PS_FILE_ENTRY_NAME_SIZE:ATR_PS_FILE_ENTRY_NAME_SIZE + ATR_PS_FILE_ENTRY_SECTOR_SIZE])[0]

        unused_byte = entry_data[ATR_PS_FILE_ENTRY_NAME_SIZE + ATR_PS_FILE_ENTRY_SECTOR_SIZE]
        width = entry_data[ATR_PS_FILE_ENTRY_NAME_SIZE + ATR_PS_FILE_ENTRY_SECTOR_SIZE + ATR_PS_FILE_ENTRY_UNUSED_SIZE]
        size = struct.unpack('<H', entry_data[ATR_PS_FILE_ENTRY_NAME_SIZE + ATR_PS_FILE_ENTRY_SECTOR_SIZE + ATR_PS_FILE_ENTRY_UNUSED_SIZE + ATR_PS_FILE_ENTRY_WIDTH_SIZE:])[0]
        height = size // (width // 8)  # Calculate height based on width
        
        #Print debugging information about the entry
        #print(f"Entry: {filename}, Start Sector: {start_sector}, Width: {width}, Height: {height}, Size: {size} bytes")
        entries.append((filename, start_sector, width, height, size))
        offset += ATR_PS_FILE_ENTRY_SIZE
    
    return entries

# Read image data from the ATR file starting at a specific sector, the 
# first 126 bytes of each sector are used for image data.
# The last 2 bytes of each sector are used to point to the next sector.
# Continue reading until the number of bytes read matches the size 
# specified in the file entry or until the next sector is 0x0000.
def read_image_data(atr_data: bytes, start_sector: int, size: int) -> bytes:
    """
    Read image data from the ATR file starting at a specific sector.
    
    :param atr_data: The raw bytes of the ATR file.
    :param start_sector: The sector number where the image data starts (1-based).
    :param size: The total size of the image data in bytes.
    :return: The raw bytes of the image data.
    """
    data = bytearray()
    current_sector = start_sector

    while size > 0 and current_sector != 0:
        offset = sector_to_offset(current_sector)
        sector_data = atr_data[offset:offset + ATR_SECTOR_SIZE - 2]  # Exclude last 2 bytes
        data.extend(sector_data[:size])  # Append only as much as needed
        size -= len(sector_data)
        
        # Read next sector from the last 2 bytes of the current sector
        next_sector_bytes = atr_data[offset + ATR_SECTOR_SIZE - 2:offset + ATR_SECTOR_SIZE]


        current_sector = struct.unpack('<H', next_sector_bytes)[0]
        # if current_sector > 0x02D0 then sector is out of range, return empty data
        if current_sector > 0x02D0:
            # Convert current sector to 4-digit hexadecimal for better readability
            current_sector_in_hex = f"0x{current_sector:04X}"
            print(f"Warning: Current sector {current_sector_in_hex} is out of range, stopping read.")
            data = bytearray()  # Reset data to empty
            break
    
    return bytes(data)

def extract_file(atr_data: bytes, filename: str) -> bytes:
    """
    Extract a specific file from the ATR data by filename.
    :param atr_data: The raw bytes of the ATR file.
    :param filename: The name of the file to extract.
    :return: The raw bytes of the extracted file.
    """
    entries = read_atr_file_entries(atr_data)
    for entry in entries:
        if entry[0] == filename:
            start_sector, width, height, size = entry[1], entry[2], entry[3], entry[4]
            return read_image_data(atr_data, start_sector, size)
    raise FileNotFoundError(f"File '{filename}' not found in ATR data.")

# Return the width and height of the image from the ATR data by filename.
from typing import List, Tuple
def extract_image_geometry(atr_data: bytes, filename: str) -> Tuple[int, int]:
    """
    Extract the width and height of the image from the ATR data by filename.
    :param atr_data: The raw bytes of the ATR file.
    :param filename: The name of the file to extract geometry from.
    :return: A tuple containing (width, height) of the image.
    """
    entries = read_atr_file_entries(atr_data)
    for entry in entries:
        if entry[0] == filename:
            width = entry[2]
            height = entry[3]
            return width, height
    raise FileNotFoundError(f"File '{filename}' not found in ATR data.")

def list_files(atr_data: bytes) -> List[str]:
    """
    List all files in the ATR data.
    :param atr_data: The raw bytes of the ATR file.
    :return: A list of filenames in the ATR data.
    """
    entries = read_atr_file_entries(atr_data)
    return [entry[0] for entry in entries if entry[0]]  # Filter out empty filenames

def convert_to_png(image_data: bytes, width: int, height: int) -> bytes:
    """
    Convert the 1-bit per pixel image data to PNG format.
    :param image_data: The raw bytes of the image data.
    :param width: The width of the image in pixels.
    :param height: The height of the image in pixels.
    :return: The PNG image data as bytes.
    """
    from PIL import Image
    import io
    
    # Invert the image data (1-bit: 0->1, 1->0)
    inverted_image_data = bytes([~b & 0xFF for b in image_data])
    
    # Create a new image with mode '1' (1-bit pixels, black and white)
    img = Image.new('1', (width, height))

    # Create an empty bytearray to hold the pixel data
    pixels = bytearray()
    
    # Load the pixel data into the image
    for i in range(height):
        row_start = i * (width // 8)
        row_end = row_start + (width // 8)
        row_data = inverted_image_data[row_start:row_end]
        pixels.extend(row_data)

    # Create the image from the pixel data  
    img.frombytes(bytes(pixels))

    # Save the image to a bytes buffer
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    return buffer.getvalue()

def main():
    parser = argparse.ArgumentParser(description='Extract files from Atari 8-bit Print Shop ATR files.')
    parser.add_argument('atr_file', type=str, help='Path to the ATR file.')
    subparsers = parser.add_subparsers(dest='command')

    list_parser = subparsers.add_parser('list', help='List files in the ATR file.')

    extract_parser = subparsers.add_parser('extract', help='Extract a specific file from the ATR file.')
    extract_parser.add_argument('filename', type=str, help='Name of the file to extract.')

    extract_png_parser = subparsers.add_parser('extract-png', help='Extract a specific file and convert it to PNG.')
    extract_png_parser.add_argument('filename', type=str, help='Name of the file to extract and convert to PNG.')

    args = parser.parse_args()
    ATR_HEADER_SIZE = 16  # ATR files have a 16-byte header

    with open(args.atr_file, 'rb') as f:
        atr_data = f.read()

    offset = sector_to_offset(ATR_PS_SIGNATURE_SECTOR)

    checksignature = atr_data[offset:offset + len(ATR_PS_SIGNATURE)]
    
    if atr_data[offset:offset + len(ATR_PS_SIGNATURE)] != ATR_PS_SIGNATURE:
        print("This is not a valid Print Shop ATR file.")
        sys.exit(1)

    if args.command == 'list':
        files = list_files(atr_data)
        for filename in files:
            print(filename)

    elif args.command == 'extract':
        try:
            extracted_data = extract_file(atr_data, args.filename)
            if not extracted_data:
                print(f"File '{args.filename}' contains unexpected data.")
                sys.exit(1)
            with open(args.filename + '.PSF', 'wb') as f:
                f.write(extracted_data)
            print(f"Extracted '{args.filename}' to '{args.filename}.PSF'.")
        except FileNotFoundError as e:
            print(e)

    elif args.command == 'extract-png':
        # If the filename starts with "BO." or "FO.", it is not an image file.
        if args.filename.startswith('BO.') or args.filename.startswith('FO.'):
            print(f"File '{args.filename}': PNG extract for BO/FO not supported yet.")
            sys.exit(1)
        
        #
        try:
            extracted_data = extract_file(atr_data, args.filename)
            if not extracted_data:
                print(f"File '{args.filename}' contains unexpected data.")
                sys.exit(1)

            # Extract width and height for PNG conversion
            width, height = extract_image_geometry(atr_data, args.filename)
            png_data = convert_to_png(extracted_data, width, height)
            with open(args.filename.replace("/", "-") + '.png', 'wb') as f:
                f.write(png_data)
            print(f"Extracted '{args.filename}' and converted to '{args.filename.replace("/", "-")}.png'.")
        except FileNotFoundError as e:
            print(e)
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == '__main__':
    main()