#!/usr/bin/env python3
"""
CAN Message Converter

Converts CAN bus messages from Chinese tabular text format to standard ASC format.
Compatible with Vector CANoe, CANalyzer, and other CAN analysis tools.
"""

import re
import sys
import argparse
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime
import time


@dataclass
class CANMessage:
    """Represents a single CAN message with all required fields."""
    sequence: int
    direction: str  # "接收" or "发送"
    timestamp: str  # "HH:MM:SS.mmm.s"
    frame_id: str   # "0x12345678"
    frame_format: str  # "数据帧"
    frame_type: str    # "扩展帧" or "标准帧"
    data_length: int   # 0x08
    data_bytes: List[str]  # ["3f", "3f", "ff", ...]


@dataclass
class ConversionResult:
    """Tracks conversion statistics and results."""
    total_messages: int
    converted_messages: int
    errors: List[str]
    processing_time: float


class CANMessageParser:
    """Parses CAN messages from Chinese tabular text format."""
    
    def __init__(self):
        # Regex pattern to parse the tabular format
        # Format: 序号 传输方向 接收时间标识 帧ID 帧格式 帧类型 数据长度 数据
        self.line_pattern = re.compile(
            r'^\s*(\d+)\s+'                    # 序号 (sequence number)
            r'(\S+)\s+'                        # 传输方向 (direction: 接收/发送)
            r'(\d{1,2}:\d{2}:\d{2}\.\d{3}\.\d)\s+'  # 接收时间标识 (timestamp)
            r'(0x[0-9a-fA-F]+)\s+'            # 帧ID (frame ID)
            r'(\S+)\s+'                        # 帧格式 (frame format)
            r'(\S+)\s+'                        # 帧类型 (frame type)
            r'(0x[0-9a-fA-F]+)\s+'            # 数据长度 (data length)
            r'(.+)$'                           # 数据 (data bytes)
        )
    
    def parse_line(self, line: str) -> Optional[CANMessage]:
        """
        Parse a single line from the input file into a CANMessage object.
        
        Args:
            line: A line from the CAN message log file
            
        Returns:
            CANMessage object if parsing successful, None otherwise
        """
        # Skip header line and empty lines
        if not line.strip() or '序号' in line:
            return None
            
        match = self.line_pattern.match(line.strip())
        if not match:
            return None
            
        try:
            sequence = int(match.group(1))
            direction = match.group(2)
            timestamp = match.group(3)
            frame_id = match.group(4)
            frame_format = match.group(5)
            frame_type = match.group(6)
            data_length_str = match.group(7)
            data_bytes_str = match.group(8)
            
            # Parse data length (convert from hex string like "0x08" to int)
            data_length = int(data_length_str, 16)
            
            # Parse data bytes (split by whitespace and clean up)
            data_bytes = []
            if data_bytes_str.strip():
                data_bytes = [byte.strip() for byte in data_bytes_str.split() if byte.strip()]
            
            return CANMessage(
                sequence=sequence,
                direction=direction,
                timestamp=timestamp,
                frame_id=frame_id,
                frame_format=frame_format,
                frame_type=frame_type,
                data_length=data_length,
                data_bytes=data_bytes
            )
            
        except (ValueError, IndexError) as e:
            # Return None for malformed lines - will be handled by error reporting
            return None
    
    def validate_message(self, message: CANMessage) -> bool:
        """
        Validate that a CANMessage contains valid data.
        
        Args:
            message: CANMessage to validate
            
        Returns:
            True if message is valid, False otherwise
        """
        if not message:
            return False
            
        # Validate frame ID format (should start with 0x and be hex)
        if not re.match(r'^0x[0-9a-fA-F]+$', message.frame_id):
            return False
            
        # Validate frame ID length (standard: 11-bit, extended: 29-bit)
        frame_id_value = int(message.frame_id, 16)
        if message.frame_type == "扩展帧":
            # Extended frame: 29-bit (0x00000000 to 0x1FFFFFFF)
            if frame_id_value > 0x1FFFFFFF:
                return False
        else:
            # Standard frame: 11-bit (0x000 to 0x7FF)
            if frame_id_value > 0x7FF:
                return False
            
        # Validate data bytes are hex values (1-2 characters each)
        for byte in message.data_bytes:
            if not re.match(r'^[0-9a-fA-F]{1,2}$', byte):
                return False
                
        # Validate data length consistency
        if len(message.data_bytes) != message.data_length:
            return False
            
        # Validate data length is within CAN limits (0-8 bytes)
        if message.data_length < 0 or message.data_length > 8:
            return False
            
        # Validate direction field
        if message.direction not in ["接收", "发送"]:
            return False
            
        # Validate timestamp format
        if not re.match(r'^\d{1,2}:\d{2}:\d{2}\.\d{3}\.\d$', message.timestamp):
            return False
            
        return True
    
    def get_validation_errors(self, message: CANMessage) -> List[str]:
        """
        Get detailed validation errors for a message.
        
        Args:
            message: CANMessage to validate
            
        Returns:
            List of validation error descriptions
        """
        errors = []
        
        if not message:
            errors.append("Message is None")
            return errors
            
        # Check frame ID format
        if not re.match(r'^0x[0-9a-fA-F]+$', message.frame_id):
            errors.append(f"Invalid frame ID format: {message.frame_id}")
            
        # Check frame ID range
        try:
            frame_id_value = int(message.frame_id, 16)
            if message.frame_type == "扩展帧" and frame_id_value > 0x1FFFFFFF:
                errors.append(f"Extended frame ID out of range: {message.frame_id}")
            elif message.frame_type == "标准帧" and frame_id_value > 0x7FF:
                errors.append(f"Standard frame ID out of range: {message.frame_id}")
        except ValueError:
            errors.append(f"Cannot parse frame ID as hex: {message.frame_id}")
            
        # Check data bytes
        for i, byte in enumerate(message.data_bytes):
            if not re.match(r'^[0-9a-fA-F]{1,2}$', byte):
                errors.append(f"Invalid data byte at position {i}: {byte}")
                
        # Check data length consistency
        if len(message.data_bytes) != message.data_length:
            errors.append(f"Data length mismatch: declared {message.data_length}, actual {len(message.data_bytes)}")
            
        # Check data length range
        if message.data_length < 0 or message.data_length > 8:
            errors.append(f"Invalid data length: {message.data_length}")
            
        # Check direction
        if message.direction not in ["接收", "发送"]:
            errors.append(f"Invalid direction: {message.direction}")
            
        # Check timestamp format
        if not re.match(r'^\d{1,2}:\d{2}:\d{2}\.\d{3}\.\d$', message.timestamp):
            errors.append(f"Invalid timestamp format: {message.timestamp}")
            
        return errors


class TimestampConverter:
    """Converts timestamps from HH:MM:SS.mmm.s format to relative seconds."""
    
    def __init__(self, base_time: Optional[str] = None):
        """
        Initialize the timestamp converter.
        
        Args:
            base_time: Optional base timestamp to use as reference. If None, 
                      the first timestamp processed will be used as base.
        """
        self.base_time_seconds = None
        if base_time:
            self.base_time_seconds = self._parse_timestamp_to_seconds(base_time)
    
    def _parse_timestamp_to_seconds(self, timestamp: str) -> Optional[float]:
        """
        Parse timestamp string to total seconds since midnight.
        
        Args:
            timestamp: Timestamp in "HH:MM:SS.mmm.s" format
            
        Returns:
            Total seconds as float, or None if parsing fails
        """
        try:
            # Parse format: HH:MM:SS.mmm.s
            # Example: "11:11:36.589.0"
            match = re.match(r'^(\d{1,2}):(\d{2}):(\d{2})\.(\d{3})\.(\d)$', timestamp)
            if not match:
                return None
                
            hours = int(match.group(1))
            minutes = int(match.group(2))
            seconds = int(match.group(3))
            milliseconds = int(match.group(4))
            sub_milliseconds = int(match.group(5))
            
            # Validate ranges
            if hours > 23 or minutes > 59 or seconds > 59:
                return None
                
            # Convert to total seconds
            total_seconds = (hours * 3600 + 
                           minutes * 60 + 
                           seconds + 
                           milliseconds / 1000.0 + 
                           sub_milliseconds / 10000.0)
            
            return total_seconds
            
        except (ValueError, AttributeError):
            return None
    
    def convert_to_relative(self, timestamp: str) -> Optional[float]:
        """
        Convert timestamp to relative seconds from base time.
        
        Args:
            timestamp: Timestamp in "HH:MM:SS.mmm.s" format
            
        Returns:
            Relative time in seconds as float, or None if conversion fails
        """
        current_seconds = self._parse_timestamp_to_seconds(timestamp)
        if current_seconds is None:
            return None
            
        # Set base time if not already set (first message)
        if self.base_time_seconds is None:
            self.base_time_seconds = current_seconds
            return 0.0
            
        # Calculate relative time
        relative_time = current_seconds - self.base_time_seconds
        
        # Handle day rollover (if current time is less than base time)
        if relative_time < 0:
            # Assume we crossed midnight
            relative_time += 24 * 3600  # Add 24 hours in seconds
            
        return relative_time
    
    def reset_base_time(self, base_time: Optional[str] = None):
        """
        Reset the base time reference.
        
        Args:
            base_time: New base timestamp, or None to reset and use next timestamp as base
        """
        if base_time:
            self.base_time_seconds = self._parse_timestamp_to_seconds(base_time)
        else:
            self.base_time_seconds = None
    
    def get_base_time_seconds(self) -> Optional[float]:
        """
        Get the current base time in seconds.
        
        Returns:
            Base time in seconds since midnight, or None if not set
        """
        return self.base_time_seconds


class ASCFormatter:
    """Formats CAN messages in ASC format for output."""
    
    def __init__(self):
        """Initialize the ASC formatter."""
        pass
    
    def format_header(self) -> str:
        """
        Generate proper ASC file header with date and metadata.
        
        Returns:
            ASC format header string
        """
        # Get current date and time for header
        now = datetime.now()
        date_str = now.strftime("%d/%m/%Y %H:%M:%S.%f")[:-3]  # Remove last 3 digits of microseconds
        
        header = f"""date {date_str}
base hex  timestamps absolute
no internal events logged
// Converted from CAN message log
"""
        return header
    
    def format_message(self, message: CANMessage, relative_time: float) -> str:
        """
        Format individual messages in ASC format specification.
        
        Args:
            message: CANMessage object to format
            relative_time: Relative timestamp in seconds
            
        Returns:
            ASC format message string
        """
        # Convert direction from Chinese to Rx/Tx
        direction = "Rx" if message.direction == "接收" else "Tx"
        
        # Format frame ID - remove 0x prefix and convert to uppercase
        frame_id = message.frame_id[2:].upper()  # Remove "0x" prefix
        
        # Add 'x' suffix for extended frames
        if message.frame_type == "扩展帧":
            frame_id += "x"
        
        # Format data bytes - convert to uppercase with proper spacing
        data_bytes_formatted = self._format_data_bytes(message.data_bytes)
        
        # Format timestamp with 6 decimal places
        timestamp_str = f"{relative_time:>10.6f}"
        
        # ASC format: timestamp channel frameID direction frametype datalength databytes
        # Example:    0.000000 1  0CFE6CEEx       Rx   d 8 3F 3F FF FF 00 00 00 00
        asc_line = f"{timestamp_str} 1  {frame_id:<12} {direction}   d {message.data_length} {data_bytes_formatted}"
        
        return asc_line
    
    def _format_data_bytes(self, data_bytes: List[str]) -> str:
        """
        Convert lowercase hex to uppercase and format with proper spacing.
        Handle variable data lengths correctly (0-8 bytes).
        
        Args:
            data_bytes: List of hex byte strings
            
        Returns:
            Formatted data bytes string with uppercase hex and spaces
        """
        if not data_bytes:
            return ""
        
        # Convert each byte to uppercase, ensure 2-digit format, and join with spaces
        formatted_bytes = []
        for byte in data_bytes:
            # Clean the byte string (remove any whitespace)
            clean_byte = byte.strip()
            if clean_byte:
                # Ensure 2-digit hex format (pad with 0 if needed) and convert to uppercase
                formatted_byte = clean_byte.upper().zfill(2)
                formatted_bytes.append(formatted_byte)
        
        return " ".join(formatted_bytes)


class CANConverter:
    """Main converter class that orchestrates the conversion process."""
    
    def __init__(self, chunk_size: int = 1000):
        """
        Initialize the CAN converter.
        
        Args:
            chunk_size: Number of lines to process in each chunk for large files
        """
        self.chunk_size = chunk_size
        self.parser = CANMessageParser()
        self.timestamp_converter = TimestampConverter()
        self.formatter = ASCFormatter()
    
    def print_conversion_summary(self, result: ConversionResult, input_path: str, output_path: str):
        """
        Print a comprehensive summary of the conversion results with detailed statistics.
        
        Args:
            result: ConversionResult object with conversion statistics
            input_path: Path to input file
            output_path: Path to output file
        """
        print("\n" + "="*70)
        print("CAN MESSAGE CONVERSION SUMMARY")
        print("="*70)
        print(f"Input file:       {input_path}")
        print(f"Output file:      {output_path}")
        print(f"Processing time:  {result.processing_time:.2f} seconds")
        
        # Calculate processing speed
        if result.processing_time > 0 and result.total_messages > 0:
            messages_per_second = result.total_messages / result.processing_time
            print(f"Processing speed: {messages_per_second:.0f} messages/second")
        
        print("-"*70)
        print("CONVERSION STATISTICS:")
        print(f"  Total messages processed: {result.total_messages:,}")
        print(f"  Successfully converted:   {result.converted_messages:,}")
        print(f"  Failed conversions:       {result.total_messages - result.converted_messages:,}")
        
        if result.total_messages > 0:
            success_rate = (result.converted_messages / result.total_messages) * 100
            failure_rate = 100 - success_rate
            print(f"  Success rate:            {success_rate:.1f}%")
            print(f"  Failure rate:            {failure_rate:.1f}%")
            
            # Provide quality assessment
            if success_rate >= 95:
                quality = "EXCELLENT ✅"
            elif success_rate >= 90:
                quality = "GOOD ✅"
            elif success_rate >= 80:
                quality = "ACCEPTABLE ⚠️"
            else:
                quality = "POOR ❌"
            print(f"  Data quality:            {quality}")
        else:
            print(f"  Success rate:            N/A (no messages found)")
        
        # Error analysis
        if result.errors:
            print(f"\nERROR ANALYSIS:")
            print(f"  Total errors: {len(result.errors)}")
            
            # Categorize errors
            parse_errors = sum(1 for e in result.errors if "Failed to parse" in e)
            validation_errors = sum(1 for e in result.errors if "Validation failed" in e)
            timestamp_errors = sum(1 for e in result.errors if "timestamp" in e.lower())
            format_errors = sum(1 for e in result.errors if "format" in e.lower())
            file_errors = sum(1 for e in result.errors if any(x in e.lower() for x in ["file", "permission", "access"]))
            
            if parse_errors > 0:
                print(f"    Parse errors:       {parse_errors}")
            if validation_errors > 0:
                print(f"    Validation errors:  {validation_errors}")
            if timestamp_errors > 0:
                print(f"    Timestamp errors:   {timestamp_errors}")
            if format_errors > 0:
                print(f"    Format errors:      {format_errors}")
            if file_errors > 0:
                print(f"    File access errors: {file_errors}")
            
            print("-"*70)
            print("ERROR DETAILS (first 10):")
            # Show first 10 errors to avoid overwhelming output
            for i, error in enumerate(result.errors[:10]):
                print(f"  {i+1:2d}. {error}")
            
            if len(result.errors) > 10:
                print(f"  ... and {len(result.errors) - 10} more errors")
                print(f"\n💡 Tip: Review input file format and fix common issues to improve conversion rate")
        else:
            print(f"\n✅ No errors encountered - perfect conversion!")
        
        # Final status
        print("="*70)
        if result.converted_messages == 0:
            print("❌ CONVERSION FAILED - No messages were successfully converted")
        elif result.errors:
            print("⚠️  CONVERSION COMPLETED WITH ERRORS - Check error details above")
        else:
            print("✅ CONVERSION COMPLETED SUCCESSFULLY")
        print("="*70)
    
    def validate_file_access(self, input_path: str, output_path: str) -> List[str]:
        """
        Validate that input file exists and output file can be written.
        
        Args:
            input_path: Path to input file
            output_path: Path to output file
            
        Returns:
            List of validation error messages (empty if all valid)
        """
        errors = []
        
        # Check input file exists and is readable
        try:
            import os
            if not os.path.exists(input_path):
                errors.append(f"Input file not found: {input_path}")
                return errors  # No point checking further if file doesn't exist
                
            if not os.path.isfile(input_path):
                errors.append(f"Input path is not a file: {input_path}")
                return errors
                
            # Check file size (warn if very large)
            file_size = os.path.getsize(input_path)
            if file_size == 0:
                errors.append(f"Input file is empty: {input_path}")
            elif file_size > 500 * 1024 * 1024:  # 500MB
                print(f"Warning: Large input file detected ({file_size / (1024*1024):.1f} MB). Processing may take time.")
            
            # Try to read first few lines to ensure file is readable and has expected format
            with open(input_path, 'r', encoding='utf-8') as f:
                lines_read = 0
                has_header = False
                has_data = False
                
                for line in f:
                    lines_read += 1
                    if lines_read > 10:  # Check first 10 lines
                        break
                        
                    line = line.strip()
                    if not line:
                        continue
                        
                    # Check for expected header
                    if '序号' in line and '传输方向' in line:
                        has_header = True
                    # Check for data lines (basic format check)
                    elif re.match(r'^\s*\d+\s+', line):
                        has_data = True
                
                if not has_header and not has_data:
                    errors.append(f"Input file does not appear to contain CAN message data in expected format: {input_path}")
                    
        except FileNotFoundError:
            errors.append(f"Input file not found: {input_path}")
        except PermissionError:
            errors.append(f"Permission denied reading input file: {input_path}")
        except UnicodeDecodeError as e:
            errors.append(f"Input file encoding error (expected UTF-8): {input_path} - {str(e)}")
        except Exception as e:
            errors.append(f"Error accessing input file {input_path}: {str(e)}")
        
        # Check output file directory and write permissions
        try:
            import os
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                try:
                    os.makedirs(output_dir, exist_ok=True)
                except Exception as e:
                    errors.append(f"Cannot create output directory {output_dir}: {str(e)}")
                    return errors
            
            # Test write access
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("")  # Test write
                
        except PermissionError:
            errors.append(f"Permission denied writing to output file: {output_path}")
        except OSError as e:
            errors.append(f"Cannot write to output file {output_path}: {str(e)}")
        except Exception as e:
            errors.append(f"Error creating output file {output_path}: {str(e)}")
        
        return errors
    
    def convert_file(self, input_path: str, output_path: str) -> ConversionResult:
        """
        Convert a CAN message file from tabular format to ASC format.
        Handles file not found errors gracefully, skips malformed lines and continues processing,
        and collects comprehensive conversion statistics.
        
        Args:
            input_path: Path to input file with CAN messages in tabular format
            output_path: Path to output ASC format file
            
        Returns:
            ConversionResult with conversion statistics and any errors
        """
        start_time = time.time()
        total_messages = 0
        converted_messages = 0
        errors = []
        
        print(f"CAN Message Converter - Starting conversion")
        print(f"Input:  {input_path}")
        print(f"Output: {output_path}")
        
        # Validate file access before starting conversion
        print("Validating file access...")
        validation_errors = self.validate_file_access(input_path, output_path)
        if validation_errors:
            errors.extend(validation_errors)
            print("File validation failed:")
            for error in validation_errors:
                print(f"  ❌ {error}")
            
            processing_time = time.time() - start_time
            return ConversionResult(
                total_messages=0,
                converted_messages=0,
                errors=errors,
                processing_time=processing_time
            )
        
        print("✅ File validation passed")
        
        try:
            with open(input_path, 'r', encoding='utf-8') as input_file:
                # Count total lines for progress reporting
                print("Analyzing input file structure...")
                total_lines = sum(1 for _ in input_file)
                input_file.seek(0)  # Reset to beginning
                
                if total_lines == 0:
                    error_msg = "Input file is empty"
                    errors.append(error_msg)
                    print(f"Error: {error_msg}")
                    processing_time = time.time() - start_time
                    return ConversionResult(0, 0, errors, processing_time)
                
                print(f"Found {total_lines} lines to process")
                print(f"Processing in chunks of {self.chunk_size} lines")
                
                # Reset timestamp converter for new file
                self.timestamp_converter.reset_base_time()
                
                # Open output file for writing
                try:
                    with open(output_path, 'w', encoding='utf-8') as output_file:
                        # Write ASC header
                        try:
                            header = self.formatter.format_header()
                            output_file.write(header)
                            print("✅ ASC header written")
                        except Exception as e:
                            error_msg = f"Failed to write ASC header: {str(e)}"
                            errors.append(error_msg)
                            print(f"Error: {error_msg}")
                            raise
                        
                        # Process file in chunks
                        lines_processed = 0
                        chunk_lines = []
                        last_progress_report = 0
                        
                        for line_num, line in enumerate(input_file, 1):
                            chunk_lines.append((line_num, line))
                            
                            # Process chunk when it reaches chunk_size or at end of file
                            if len(chunk_lines) >= self.chunk_size or line_num == total_lines:
                                try:
                                    chunk_result = self._process_chunk(chunk_lines, output_file)
                                    
                                    # Update counters
                                    total_messages += chunk_result['total']
                                    converted_messages += chunk_result['converted']
                                    errors.extend(chunk_result['errors'])
                                    
                                except Exception as e:
                                    chunk_error = f"Critical error processing chunk at line {line_num}: {str(e)}"
                                    errors.append(chunk_error)
                                    print(f"❌ {chunk_error}")
                                    # Continue processing next chunk instead of failing completely
                                
                                lines_processed += len(chunk_lines)
                                
                                # Report progress (avoid too frequent updates)
                                if total_lines > 0:
                                    progress = (lines_processed / total_lines) * 100
                                    if progress - last_progress_report >= 10 or line_num == total_lines:  # Report every 10%
                                        print(f"Progress: {progress:.1f}% ({lines_processed}/{total_lines} lines) - "
                                              f"Messages: {converted_messages}/{total_messages} converted")
                                        last_progress_report = progress
                                
                                # Clear chunk for next iteration
                                chunk_lines = []
                        
                        # Ensure output file is properly flushed
                        output_file.flush()
                        print("✅ Output file written and flushed")
                        
                except IOError as e:
                    error_msg = f"I/O error writing output file {output_path}: {str(e)}"
                    errors.append(error_msg)
                    print(f"❌ {error_msg}")
                except Exception as e:
                    error_msg = f"Unexpected error writing output file {output_path}: {str(e)}"
                    errors.append(error_msg)
                    print(f"❌ {error_msg}")
                    
        except FileNotFoundError:
            error_msg = f"Input file not found: {input_path}"
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            
        except PermissionError as e:
            error_msg = f"Permission denied accessing files: {str(e)}"
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            
        except UnicodeDecodeError as e:
            error_msg = f"File encoding error (expected UTF-8): {input_path} - {str(e)}"
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            
        except MemoryError:
            error_msg = f"Out of memory processing file: {input_path}. Try reducing chunk size."
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            
        except KeyboardInterrupt:
            error_msg = "Conversion interrupted by user"
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            
        except Exception as e:
            error_msg = f"Unexpected error during conversion: {str(e)}"
            errors.append(error_msg)
            print(f"❌ {error_msg}")
            import traceback
            print("Full error traceback:")
            traceback.print_exc()
        
        processing_time = time.time() - start_time
        
        result = ConversionResult(
            total_messages=total_messages,
            converted_messages=converted_messages,
            errors=errors,
            processing_time=processing_time
        )
        
        # Print conversion summary
        self.print_conversion_summary(result, input_path, output_path)
        
        return result
    
    def _process_chunk(self, chunk_lines: List[tuple], output_file) -> dict:
        """
        Process a chunk of lines and write converted messages to output file.
        Skips malformed lines and continues processing, collecting detailed error information.
        
        Args:
            chunk_lines: List of (line_number, line_content) tuples
            output_file: Open file handle for writing ASC output
            
        Returns:
            Dictionary with chunk processing statistics including:
            - total: number of message lines processed
            - converted: number of successfully converted messages
            - errors: list of error messages with line numbers
            - skipped: number of lines skipped (empty/header)
        """
        chunk_total = 0
        chunk_converted = 0
        chunk_errors = []
        chunk_skipped = 0
        
        for line_num, line in chunk_lines:
            # Skip empty lines and header lines
            line_stripped = line.strip()
            if not line_stripped:
                chunk_skipped += 1
                continue
                
            if '序号' in line_stripped and '传输方向' in line_stripped:
                chunk_skipped += 1
                continue
                
            chunk_total += 1
            
            try:
                # Parse the message
                message = self.parser.parse_line(line)
                if message is None:
                    chunk_errors.append(f"Line {line_num}: Failed to parse line format - '{line_stripped[:50]}{'...' if len(line_stripped) > 50 else ''}'")
                    continue
                
                # Validate the message
                if not self.parser.validate_message(message):
                    validation_errors = self.parser.get_validation_errors(message)
                    error_details = "; ".join(validation_errors)
                    chunk_errors.append(f"Line {line_num}: Validation failed - {error_details}")
                    continue
                
                # Convert timestamp to relative time
                relative_time = self.timestamp_converter.convert_to_relative(message.timestamp)
                if relative_time is None:
                    chunk_errors.append(f"Line {line_num}: Failed to convert timestamp '{message.timestamp}' - invalid format")
                    continue
                
                # Format message in ASC format
                try:
                    asc_line = self.formatter.format_message(message, relative_time)
                    output_file.write(asc_line + '\n')
                    chunk_converted += 1
                    
                except Exception as e:
                    chunk_errors.append(f"Line {line_num}: Failed to format ASC message - {str(e)}")
                    continue
                    
            except Exception as e:
                # Catch any unexpected errors during line processing
                chunk_errors.append(f"Line {line_num}: Unexpected error processing line - {str(e)}")
                continue
        
        return {
            'total': chunk_total,
            'converted': chunk_converted,
            'errors': chunk_errors,
            'skipped': chunk_skipped
        }


def create_argument_parser():
    """
    Create and configure the command-line argument parser.
    
    Returns:
        argparse.ArgumentParser: Configured argument parser
    """
    parser = argparse.ArgumentParser(
        description="Convert CAN bus messages from Chinese tabular text format to standard ASC format",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s input.txt                    # Convert input.txt to input.asc
  %(prog)s input.txt -o output.asc      # Convert input.txt to output.asc
  %(prog)s data/can_log.txt -o results/converted.asc

Supported input format:
  Tabular text with Chinese headers containing CAN message data:
  序号 传输方向 接收时间标识 帧ID 帧格式 帧类型 数据长度 数据

Output format:
  Standard ASC format compatible with Vector CANoe, CANalyzer, and other CAN analysis tools.
        """
    )
    
    # Required input file argument
    parser.add_argument(
        'input_file',
        help='Path to input file containing CAN messages in tabular format'
    )
    
    # Optional output file argument
    parser.add_argument(
        '-o', '--output',
        dest='output_file',
        help='Path to output ASC file (default: input filename with .asc extension)'
    )
    
    # Optional chunk size for large file processing
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=1000,
        help='Number of lines to process in each chunk for large files (default: 1000)'
    )
    
    return parser


def generate_default_output_filename(input_path: str) -> str:
    """
    Generate default output filename with .asc extension based on input filename.
    
    Args:
        input_path: Path to input file
        
    Returns:
        Default output file path with .asc extension
    """
    import os
    
    # Get the input filename without extension
    input_dir = os.path.dirname(input_path)
    input_basename = os.path.basename(input_path)
    input_name, _ = os.path.splitext(input_basename)
    
    # Generate output filename with .asc extension
    output_filename = f"{input_name}.asc"
    
    # Combine with input directory to create full path
    if input_dir:
        output_path = os.path.join(input_dir, output_filename)
    else:
        output_path = output_filename
    
    return output_path


def display_usage_help():
    """
    Display helpful usage information when arguments are missing or invalid.
    """
    print("CAN Message Converter")
    print("=" * 50)
    print("Converts CAN bus messages from Chinese tabular format to standard ASC format.")
    print()
    print("Usage:")
    print("  python can_converter.py <input_file> [options]")
    print()
    print("Required:")
    print("  input_file              Path to input file with CAN messages")
    print()
    print("Options:")
    print("  -o, --output FILE       Output ASC file path (default: input_name.asc)")
    print("  --chunk-size N          Lines per processing chunk (default: 1000)")
    print("  -h, --help              Show detailed help message")
    print()
    print("Examples:")
    print("  python can_converter.py data.txt")
    print("  python can_converter.py data.txt -o converted.asc")
    print("  python can_converter.py large_file.txt --chunk-size 5000")
    print()


def show_common_error_solutions(error_type: str):
    """
    Display helpful error messages and solutions for common issues.
    
    Args:
        error_type: Type of error encountered
    """
    print("\n" + "=" * 60)
    print("TROUBLESHOOTING GUIDE")
    print("=" * 60)
    
    if error_type == "file_not_found":
        print("❌ Input file not found")
        print()
        print("Common solutions:")
        print("• Check that the file path is correct")
        print("• Use absolute path if file is in different directory")
        print("• Ensure file exists and is accessible")
        print("• Check file permissions")
        print()
        print("Example:")
        print("  python can_converter.py /full/path/to/your/file.txt")
        
    elif error_type == "invalid_format":
        print("❌ Input file format not recognized")
        print()
        print("Expected format:")
        print("• Text file with Chinese headers")
        print("• Columns: 序号 传输方向 接收时间标识 帧ID 帧格式 帧类型 数据长度 数据")
        print("• Tab or space-separated values")
        print()
        print("Example valid line:")
        print("  0  接收  11:11:36.589.0  0x0cfe6cee  数据帧  扩展帧  0x08  3f 3f ff ff 00 00 00 00")
        
    elif error_type == "permission_denied":
        print("❌ File access permission denied")
        print()
        print("Common solutions:")
        print("• Check file/directory permissions")
        print("• Run with appropriate user privileges")
        print("• Ensure output directory exists and is writable")
        print("• Close file if it's open in another application")
        
    elif error_type == "encoding_error":
        print("❌ File encoding error")
        print()
        print("Common solutions:")
        print("• Ensure input file is saved in UTF-8 encoding")
        print("• Convert file encoding using text editor")
        print("• Check for special characters in file")
        
    elif error_type == "memory_error":
        print("❌ Out of memory processing large file")
        print()
        print("Common solutions:")
        print("• Reduce chunk size: --chunk-size 500")
        print("• Close other applications to free memory")
        print("• Process file in smaller parts")
        print("• Use a machine with more RAM")
        
    print("=" * 60)


def main():
    """
    Main entry point for the command-line interface.
    Handles argument parsing, file validation, and conversion orchestration.
    Provides comprehensive error handling and user guidance.
    """
    # Handle case where no arguments are provided
    if len(sys.argv) == 1:
        display_usage_help()
        sys.exit(1)
    
    # Create and parse command-line arguments
    parser = create_argument_parser()
    
    try:
        args = parser.parse_args()
    except SystemExit as e:
        # argparse calls sys.exit() on error, catch it to provide better guidance
        if e.code != 0:  # Error occurred (not just --help)
            print("\n💡 Need help? Use: python can_converter.py --help")
        raise
    
    # Get input file path
    input_path = args.input_file
    
    # Generate output file path if not provided
    if args.output_file:
        output_path = args.output_file
    else:
        output_path = generate_default_output_filename(input_path)
        print(f"📁 Output file: {output_path}")
    
    # Validate chunk size
    if args.chunk_size <= 0:
        print("❌ Error: Chunk size must be a positive integer")
        print(f"   You provided: {args.chunk_size}")
        print("   Try: --chunk-size 1000")
        sys.exit(1)
    
    # Display conversion start information
    print(f"🚀 Starting CAN message conversion...")
    print(f"📥 Input:  {input_path}")
    print(f"📤 Output: {output_path}")
    print(f"⚙️  Chunk size: {args.chunk_size}")
    
    # Create converter instance and perform conversion
    try:
        converter = CANConverter(chunk_size=args.chunk_size)
        result = converter.convert_file(input_path, output_path)
        
        # Provide final status and exit codes
        if result.converted_messages == 0:
            print("\n❌ CONVERSION FAILED: No messages were successfully converted")
            
            # Analyze errors to provide specific guidance
            if any("not found" in error.lower() for error in result.errors):
                show_common_error_solutions("file_not_found")
            elif any("format" in error.lower() for error in result.errors):
                show_common_error_solutions("invalid_format")
            elif any("permission" in error.lower() for error in result.errors):
                show_common_error_solutions("permission_denied")
            elif any("encoding" in error.lower() for error in result.errors):
                show_common_error_solutions("encoding_error")
            
            sys.exit(1)
            
        elif result.errors:
            print(f"\n⚠️  CONVERSION COMPLETED WITH WARNINGS")
            print(f"✅ Successfully converted: {result.converted_messages:,} messages")
            print(f"⚠️  Errors encountered: {len(result.errors)}")
            print("\n💡 Check the error details above to improve data quality")
            sys.exit(2)  # Partial success
            
        else:
            print(f"\n🎉 CONVERSION COMPLETED SUCCESSFULLY!")
            print(f"✅ Converted {result.converted_messages:,} messages in {result.processing_time:.2f} seconds")
            print(f"📁 Output saved to: {output_path}")
            sys.exit(0)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Conversion interrupted by user (Ctrl+C)")
        print("🗑️  Partial output file may exist and should be deleted")
        sys.exit(130)  # Standard exit code for SIGINT
        
    except FileNotFoundError:
        print(f"\n❌ Input file not found: {input_path}")
        show_common_error_solutions("file_not_found")
        sys.exit(1)
        
    except PermissionError as e:
        print(f"\n❌ Permission denied: {str(e)}")
        show_common_error_solutions("permission_denied")
        sys.exit(1)
        
    except UnicodeDecodeError as e:
        print(f"\n❌ File encoding error: {str(e)}")
        show_common_error_solutions("encoding_error")
        sys.exit(1)
        
    except MemoryError:
        print(f"\n❌ Out of memory processing file: {input_path}")
        show_common_error_solutions("memory_error")
        sys.exit(1)
        
    except Exception as e:
        print(f"\n❌ Unexpected error occurred: {str(e)}")
        print("\n🐛 This might be a bug. Please report it with:")
        print(f"   • Input file characteristics")
        print(f"   • Command used: {' '.join(sys.argv)}")
        print(f"   • Error message above")
        
        # Print traceback for debugging
        import traceback
        print("\nDetailed error information:")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()