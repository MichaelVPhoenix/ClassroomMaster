from bs4 import BeautifulSoup
import csv
import re
import os
import tempfile
from typing import Dict, List, Tuple, Optional
import math


class HTMLClassParser:
    """Parser for HTML files containing student class data"""

    def __init__(self):
        self.photo_map = {}
        self.classes = {}

    def parse_html_file(self, html_file_path: str) -> Dict[str, Dict]:
        """Parse HTML file and return classes data"""
        try:
            with open(html_file_path, "r", encoding="utf-8") as f:
                soup = BeautifulSoup(f, "html.parser")

            self._build_photo_map(soup)
            self._extract_classes(soup)

            return self.classes

        except Exception as e:
            raise Exception(f"Error parsing HTML file: {str(e)}")

    def _build_photo_map(self, soup):
        """Build mapping from school ID to photo path"""
        self.photo_map = {}
        for gallery_table in soup.find_all("table"):
            imgs = gallery_table.find_all("img")
            for img in imgs:
                src = img.get("src")
                if src:
                    # Extract school ID from filename
                    match = re.search(r'(\d+)\.', src)
                    if match:
                        school_id = match.group(1)
                        self.photo_map[school_id] = src

    def _is_student_table(self, table) -> bool:
        """Check if table contains student data"""
        header = table.find("tr")
        if not header:
            return False
        headers = [th.get_text(strip=True) for th in header.find_all("b")]
        key_columns = {"School ID", "Surname", "Preferred Name", "Forename (Firstname)"}
        return any(col in headers for col in key_columns)

    def _sanitize_filename(self, name: str) -> str:
        """Clean filename for safe usage"""
        return re.sub(r'[^\w\d]+', '_', name)

    def _extract_classes(self, soup):
        """Extract all classes from the HTML"""
        self.classes = {}

        for table in soup.find_all("table"):
            if self._is_student_table(table):
                # Get headers
                header_row = table.find("tr")
                headers = [th.get_text(strip=True) for th in header_row.find_all("b")]

                # Find Set Name
                set_name = "Unknown"
                for prev_table in table.find_all_previous("table", limit=2):
                    text = prev_table.get_text()
                    match = re.search(r"Set Name:\s*(\S+)", text)
                    if match:
                        set_name = self._sanitize_filename(match.group(1))
                        break
                    match_tutor = re.search(r"Tutor List\s*(\S+)", text)
                    if match_tutor:
                        set_name = "Tutor Seating Plan"
                        break

                # Skip Unknown classes
                if set_name.lower() in ['unknown', 'unknown_class']:
                    continue

                if set_name not in self.classes:
                    self.classes[set_name] = {
                        "headers": headers + ["Photo Path"],
                        "students": []
                    }

                # Extract student rows
                student_rows = table.find_all("tr")[1:]  # skip header
                for row in student_rows:
                    cols = [td.get_text(strip=True) for td in row.find_all("td")]
                    if not any(cols):
                        continue

                    # Remove serial number if present
                    if re.match(r"^\d+\.$", cols[0]):
                        cols = cols[1:]

                    # Pad/truncate to match headers
                    if len(cols) < len(headers):
                        cols += [""] * (len(headers) - len(cols))
                    else:
                        cols = cols[:len(headers)]

                    # Add photo path using School ID
                    school_id = cols[0] if cols else ""
                    photo_path = self.photo_map.get(school_id, "")

                    self.classes[set_name]["students"].append(cols + [photo_path])

    def get_class_names(self) -> List[str]:
        """Get list of available class names, excluding Unknown classes"""
        return [name for name in self.classes.keys() if name.lower() not in ['unknown']]

    def get_class_data(self, class_name: str) -> Optional[Dict]:
        """Get data for specific class"""
        return self.classes.get(class_name)

    def calculate_optimal_grid_size(self, num_students: int) -> Tuple[int, int]:
        """Calculate optimal grid size for given number of students"""
        if num_students <= 0:
            return (1, 1)

        # Try to make it as square as possible
        sqrt_students = math.sqrt(num_students)
        rows = math.ceil(sqrt_students)
        cols = math.ceil(num_students / rows)

        # Ensure we have enough seats
        while rows * cols < num_students:
            if rows <= cols:
                rows += 1
            else:
                cols += 1

        return (rows, cols)

    def save_class_to_csv(self, class_name: str, output_path: str) -> bool:
        """Save specific class data to CSV file"""
        if class_name not in self.classes:
            return False

        try:
            data = self.classes[class_name]
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, quoting=csv.QUOTE_ALL)
                writer.writerow(data["headers"])
                for student in data["students"]:
                    writer.writerow([str(col) for col in student])
            return True
        except Exception:
            return False
