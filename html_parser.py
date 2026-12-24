from bs4 import BeautifulSoup
import csv
import re
import os
import tempfile
from typing import Dict, List, Tuple, Optional
from urllib.parse import unquote
import math


class HTMLClassParser:
    """Parser for HTML files containing student class data"""

    def __init__(self):
        self.photo_map = {}
        self.classes = {}
        self.html_folder = ""

    def parse_html_file(self, html_file_path: str) -> Dict[str, Dict]:
        """Parse HTML file and return classes data"""
        try:
            with open(html_file_path, "r", encoding="utf-8") as f:
                soup = BeautifulSoup(f, "html.parser")

            self.html_folder = os.path.dirname(os.path.abspath(html_file_path))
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
                if src and "://" not in src and not src.startswith("data:"):  # a file saved with the page
                    # Extract school ID from filename
                    match = re.search(r'(\d+)\.', src)
                    if match:
                        school_id = match.group(1)
                        # The page names the file relative to itself. The app needs the full path.
                        path = os.path.join(self.html_folder, unquote(src.partition("?")[0]))
                        self.photo_map[school_id] = os.path.normpath(path)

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

    def _next_student_table(self, element):
        """The first table with students after this place in the page"""
        return next(filter(self._is_student_table, element.find_all_next("table")))

    def _class_name(self, table) -> Optional[str]:
        """Name of the class a student table belongs to, or None without a name.

        It is in one of the two tables before it. A group can go on in more student tables, which do not count.
        """
        other_tables = 0
        for label in table.find_all_previous("table"):
            text = "\n".join(label.stripped_strings)
            match = re.search(r"Set Name:\s*(.+?)(?=\s+Set \w+:|\n|$)", text)
            if match:
                return self._sanitize_filename(match.group(1))
            if "Tutor List" in text:
                # The heading reads "Name - INITIALS (Name) Tutor List". The initials tell the groups apart.
                first_table = self._next_student_table(label)  # a group can go on in a second table
                for heading in table.find_all_previous(string=re.compile("Tutor List")):  # nearest first
                    if self._next_student_table(heading) is not first_table:
                        break  # this heading belongs to the group before
                    match = re.search(r"-\s+(\S+)\s+\([^)]*\)\s+Tutor List", heading)
                    if match:
                        return self._sanitize_filename(f"Tutor {match.group(1)}")
                return "Tutor"
            if not self._is_student_table(label):
                other_tables += 1
            if other_tables == 2 or (other_tables and self._is_student_table(label)):
                break  # too far away: this would be the name of another group
        return None

    def _extract_classes(self, soup):
        """Extract all classes from the HTML"""
        self.classes = {}

        for table in soup.find_all("table"):
            if self._is_student_table(table):
                # Get headers
                header_row = table.find("tr")
                headers = [th.get_text(strip=True) for th in header_row.find_all("b")]

                # Skip tables without a class name
                set_name = self._class_name(table)
                if set_name is None:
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

    @staticmethod
    def calculate_optimal_grid_size(num_students: int) -> Tuple[int, int]:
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
