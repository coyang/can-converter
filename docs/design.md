# CAN Message Converter Design Document

## Overview

The CAN Message Converter is a Python script that transforms CAN bus message logs from a Chinese tabular text format to the standard ASC format. The tool processes large files efficiently using streaming techniques and provides comprehensive error handling and validation.

## Architecture

The converter follows a simple pipeline architecture:

```
Input File → Parser → Converter → ASC Writer → Output File
```

### Core Components:
- **File Reader**: Handles large file reading with streaming
- **Message Parser**: Extracts and validates CAN message data from text lines
- **Format Converter**: Transforms parsed data to ASC format
- **ASC Writer**: Outputs formatted ASC messages to file
- **Error Handler**: Manages validation errors and logging

## Components and Interfaces

### 1. CANMessageParser Class
```python
class CANMessageParser:
    def parse_line(self, line: str) -> Optional[CANMessage]
    def validate_message(self, message: CANMessage) -> bool
```

**Responsibilities:**
- Parse individual lines from input file
- Extract sequence number, direction, timestamp, frame ID, data length, and data bytes
- Validate hexadecimal format for IDs and data
- Handle malformed lines gracefully

### 2. TimestampConverter Class
```python
class TimestampConverter:
    def __init__(self, base_time: str)
    def convert_to_relative(self, timestamp: str) -> float
```

**Responsibilities:**
- Convert "HH:MM:SS.mmm.s" format to relative seconds
- Calculate time differences from first message
- Handle timestamp parsing errors

### 3. ASCFormatter Class
```python
class ASCFormatter:
    def format_header(self) -> str
    def format_message(self, message: CANMessage, relative_time: float) -> str
```

**Responsibilities:**
- Generate ASC file header with metadata
- Format individual messages in ASC format
- Handle extended vs standard frame formatting

### 4. CANConverter (Main Class)
```python
class CANConverter:
    def convert_file(self, input_path: str, output_path: str) -> ConversionResult
    def process_chunk(self, lines: List[str]) -> List[str]
```

**Responsibilities:**
- Orchestrate the conversion process
- Handle file I/O operations
- Manage progress reporting
- Coordinate error handling

## Data Models

### CANMessage
```python
@dataclass
class CANMessage:
    sequence: int
    direction: str  # "接收" or "发送"
    timestamp: str  # "HH:MM:SS.mmm.s"
    frame_id: str   # "0x12345678"
    frame_format: str  # "数据帧"
    frame_type: str    # "扩展帧" or "标准帧"
    data_length: int   # 0x08
    data_bytes: List[str]  # ["3f", "3f", "ff", ...]
```

### ConversionResult
```python
@dataclass
class ConversionResult:
    total_messages: int
    converted_messages: int
    errors: List[str]
    processing_time: float
```

## Format Specifications

### Input Format (Chinese Tabular)
```
序号    传输方向  接收时间标识       帧ID        帧格式  帧类型  数据长度   数据
0       接收     11:11:36.589.0    0x0cfe6cee  数据帧  扩展帧  0x08      3f 3f ff ff 00 00 00 00
```

### Output Format (ASC)
```
date 24/9/2025 13:51:52.591
base hex  timestamps absolute
no internal events logged
// Converted from CAN message log
   0.000000 1  0CFE6CEEx       Rx   d 8 3F 3F FF FF 00 00 00 00
```

### ASC Format Rules:
- Timestamps are relative seconds with 6 decimal places
- Frame IDs are uppercase hex without "0x" prefix
- Extended frames have "x" suffix
- Direction: "Rx" for receive, "Tx" for transmit
- Data bytes are uppercase hex separated by spaces

## Error Handling

### Validation Errors:
- Invalid hexadecimal frame IDs
- Malformed data bytes
- Invalid timestamp format
- Missing required fields

### File Errors:
- Input file not found
- Output file write permissions
- Disk space issues

### Error Recovery:
- Skip malformed lines and continue processing
- Log all errors with line numbers
- Provide summary of conversion success rate

## Testing Strategy

### Unit Tests:
- Message parsing with valid and invalid data
- Timestamp conversion accuracy
- ASC formatting compliance
- Error handling scenarios

### Integration Tests:
- End-to-end file conversion
- Large file processing performance
- Memory usage validation

### Test Data:
- Sample CAN message files with various formats
- Edge cases: empty files, malformed data
- Performance test with large files (>50MB)

## Performance Considerations

### Memory Management:
- Process files in chunks to handle large files
- Use generators for line-by-line processing
- Limit memory usage regardless of file size

### Processing Efficiency:
- Regex patterns for fast parsing
- Minimal string operations
- Batch writing to output file

### Scalability:
- Target processing speed: >10,000 messages/second
- Memory usage: <100MB regardless of input file size
- Support files up to 1GB+