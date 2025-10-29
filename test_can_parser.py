#!/usr/bin/env python3
"""
Unit tests for CAN message parsing functionality.

Tests the CANMessageParser class for parsing valid messages, handling malformed input,
and validation error detection.
"""

import unittest
from can_converter import CANMessageParser, CANMessage


class TestCANMessageParser(unittest.TestCase):
    """Test cases for CANMessageParser class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.parser = CANMessageParser()
    
    def test_parse_valid_message_line(self):
        """Test parsing of valid message lines."""
        # Test standard frame with typical data
        line = "0       接收     11:11:36.589.0    0x0cfe6cee  数据帧  扩展帧  0x08      3f 3f ff ff 00 00 00 00"
        message = self.parser.parse_line(line)
        
        self.assertIsNotNone(message)
        self.assertEqual(message.sequence, 0)
        self.assertEqual(message.direction, "接收")
        self.assertEqual(message.timestamp, "11:11:36.589.0")
        self.assertEqual(message.frame_id, "0x0cfe6cee")
        self.assertEqual(message.frame_format, "数据帧")
        self.assertEqual(message.frame_type, "扩展帧")
        self.assertEqual(message.data_length, 8)
        self.assertEqual(message.data_bytes, ["3f", "3f", "ff", "ff", "00", "00", "00", "00"])
    
    def test_parse_valid_send_message(self):
        """Test parsing of valid send message."""
        line = "1       发送     11:11:37.123.5    0x123       数据帧  标准帧  0x04      aa bb cc dd"
        message = self.parser.parse_line(line)
        
        self.assertIsNotNone(message)
        self.assertEqual(message.sequence, 1)
        self.assertEqual(message.direction, "发送")
        self.assertEqual(message.timestamp, "11:11:37.123.5")
        self.assertEqual(message.frame_id, "0x123")
        self.assertEqual(message.frame_type, "标准帧")
        self.assertEqual(message.data_length, 4)
        self.assertEqual(message.data_bytes, ["aa", "bb", "cc", "dd"])
    
    def test_parse_zero_length_data_message(self):
        """Test parsing message with zero data length but some data field content."""
        # Use a dash or similar placeholder for zero-length data
        line = "2       接收     11:11:38.000.0    0x456       数据帧  标准帧  0x00      -"
        message = self.parser.parse_line(line)
        
        self.assertIsNotNone(message)
        self.assertEqual(message.data_length, 0)
        # Note: parser will include the placeholder in data_bytes, validation will catch the mismatch
        self.assertEqual(len(message.data_bytes), 1)
    
    def test_parse_message_with_trailing_empty_data(self):
        """Test parsing message with trailing empty data field."""
        line = "2       接收     11:11:38.000.0    0x456       数据帧  标准帧  0x00      "
        message = self.parser.parse_line(line)
        
        # Current implementation expects at least some data field content
        # This test documents the current behavior - completely empty data at end causes parse failure
        self.assertIsNone(message)
    
    def test_parse_header_line_returns_none(self):
        """Test that header line returns None."""
        header_line = "序号    传输方向  接收时间标识       帧ID        帧格式  帧类型  数据长度   数据"
        message = self.parser.parse_line(header_line)
        self.assertIsNone(message)
    
    def test_parse_empty_line_returns_none(self):
        """Test that empty line returns None."""
        message = self.parser.parse_line("")
        self.assertIsNone(message)
        
        message = self.parser.parse_line("   ")
        self.assertIsNone(message)
    
    def test_parse_malformed_missing_fields(self):
        """Test handling of malformed input with missing fields."""
        # Missing data field
        line = "0       接收     11:11:36.589.0    0x123  数据帧  标准帧  0x04"
        message = self.parser.parse_line(line)
        self.assertIsNone(message)
        
        # Missing multiple fields
        line = "0       接收     11:11:36.589.0"
        message = self.parser.parse_line(line)
        self.assertIsNone(message)
    
    def test_parse_malformed_invalid_sequence(self):
        """Test handling of invalid sequence number."""
        line = "abc     接收     11:11:36.589.0    0x123  数据帧  标准帧  0x04      aa bb cc dd"
        message = self.parser.parse_line(line)
        self.assertIsNone(message)
    
    def test_parse_malformed_invalid_data_length(self):
        """Test handling of invalid data length format."""
        line = "0       接收     11:11:36.589.0    0x123  数据帧  标准帧  invalid   aa bb cc dd"
        message = self.parser.parse_line(line)
        self.assertIsNone(message)
    
    def test_validate_valid_message(self):
        """Test validation of valid messages."""
        # Valid extended frame
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="0x0cfe6cee",
            frame_format="数据帧",
            frame_type="扩展帧",
            data_length=8,
            data_bytes=["3f", "3f", "ff", "ff", "00", "00", "00", "00"]
        )
        self.assertTrue(self.parser.validate_message(message))
        
        # Valid standard frame
        message = CANMessage(
            sequence=1,
            direction="发送",
            timestamp="11:11:37.123.5",
            frame_id="0x123",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=4,
            data_bytes=["aa", "bb", "cc", "dd"]
        )
        self.assertTrue(self.parser.validate_message(message))
    
    def test_validate_invalid_frame_id_format(self):
        """Test validation error for invalid frame ID format."""
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="123",  # Missing 0x prefix
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=2,
            data_bytes=["aa", "bb"]
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_invalid_frame_id_range(self):
        """Test validation error for frame ID out of range."""
        # Standard frame with ID too large
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="0xFFF",  # > 0x7FF for standard frame
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=2,
            data_bytes=["aa", "bb"]
        )
        self.assertFalse(self.parser.validate_message(message))
        
        # Extended frame with ID too large
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="0x20000000",  # > 0x1FFFFFFF for extended frame
            frame_format="数据帧",
            frame_type="扩展帧",
            data_length=2,
            data_bytes=["aa", "bb"]
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_invalid_data_bytes(self):
        """Test validation error for invalid data bytes."""
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="0x123",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=3,
            data_bytes=["aa", "gg", "cc"]  # "gg" is not valid hex
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_data_length_mismatch(self):
        """Test validation error for data length mismatch."""
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="11:11:36.589.0",
            frame_id="0x123",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=4,  # Says 4 bytes
            data_bytes=["aa", "bb"]  # But only 2 bytes provided
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_invalid_direction(self):
        """Test validation error for invalid direction."""
        message = CANMessage(
            sequence=0,
            direction="invalid",  # Should be "接收" or "发送"
            timestamp="11:11:36.589.0",
            frame_id="0x123",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=2,
            data_bytes=["aa", "bb"]
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_invalid_timestamp_format(self):
        """Test validation error for invalid timestamp format."""
        message = CANMessage(
            sequence=0,
            direction="接收",
            timestamp="invalid_time",  # Invalid format
            frame_id="0x123",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=2,
            data_bytes=["aa", "bb"]
        )
        self.assertFalse(self.parser.validate_message(message))
    
    def test_validate_none_message(self):
        """Test validation of None message."""
        self.assertFalse(self.parser.validate_message(None))
    
    def test_get_validation_errors(self):
        """Test detailed validation error reporting."""
        message = CANMessage(
            sequence=0,
            direction="invalid",
            timestamp="bad_time",
            frame_id="bad_id",
            frame_format="数据帧",
            frame_type="标准帧",
            data_length=2,
            data_bytes=["gg", "hh"]  # Invalid hex
        )
        
        errors = self.parser.get_validation_errors(message)
        self.assertGreater(len(errors), 0)
        
        # Check that specific error types are detected
        error_text = " ".join(errors)
        self.assertIn("Invalid frame ID format", error_text)
        self.assertIn("Invalid direction", error_text)
        self.assertIn("Invalid timestamp format", error_text)
        self.assertIn("Invalid data byte", error_text)


if __name__ == '__main__':
    unittest.main()