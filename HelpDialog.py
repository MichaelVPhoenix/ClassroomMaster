from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QPushButton,
                             QDialog, QScrollArea, QTextEdit)
from PyQt5.QtCore import Qt


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ClassroomMaster - User Guide")
        self.setModal(True)
        self.setMinimumSize(800, 600)
        self.resize(900, 700)
        self.setup_ui()
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowContextHelpButtonHint
        )

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Create scrollable text area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        # Create text widget with the help content
        help_text = QTextEdit()
        help_text.setReadOnly(True)
        help_text.setHtml(self.get_help_content())

        scroll_area.setWidget(help_text)
        layout.addWidget(scroll_area)

        # Close button
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        close_btn.setDefault(True)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

    def get_help_content(self):
        return """
        <html>
        <head>
            <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; margin: 20px; }
                h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
                h2 { color: #34495e; margin-top: 30px; margin-bottom: 15px; }
                h3 { color: #7f8c8d; margin-top: 20px; margin-bottom: 10px; }
                .tip { background-color: #e8f4fd; padding: 15px; border-left: 4px solid #3498db; margin: 15px 0; }
                .warning { background-color: #fdf2e8; padding: 15px; border-left: 4px solid #f39c12; margin: 15px 0; }
                ol, ul { margin-left: 20px; }
                li { margin-bottom: 5px; }
                code { background-color: #f4f4f4; padding: 2px 5px; border-radius: 3px; }
            </style>
        </head>
        <body>
            <h1>ClassroomMaster Desktop - User Guide</h1>

            <h2>Getting Started</h2>
            <p>When you first open ClassroomMaster, you'll see the Home tab with quick action buttons and a list of recent classes. Here's how to use the main features:</p>

            <h2>Creating a New Class</h2>
            <ol>
                <li><strong>Click "Create New Class"</strong> on the Home tab or use File &gt; New Class</li>
                <li><strong>Enter a class name</strong> (avoid special characters like / \\ : * ? " &lt; &gt; |)</li>
                <li><strong>Set initial grid size</strong> - choose rows and columns for your classroom layout
                    <ul><li>You can move, add and remove desks later: click "Desks" above the room</li>
                    <li>Consider your actual classroom layout when choosing dimensions</li></ul>
                </li>
                <li><strong>Click OK</strong> - your new class tab will open automatically</li>
            </ol>

            <h2>Adding Students to Your Class</h2>
            <p>Once you have a class open:</p>
            <ol>
                <li><strong>Click "Add Student"</strong> in the left panel</li>
                <li><strong>Fill in student details:</strong>
                    <ul>
                        <li><strong>Name:</strong> Student's first/given name</li>
                        <li><strong>Surname:</strong> Student's last/family name</li>
                        <li><strong>Preferred Name:</strong> What the student likes to be called (optional)</li>
                        <li><strong>Photo:</strong> Click "Browse for Photo" to add a picture</li>
                    </ul>
                </li>
                <li><strong>Click OK</strong> to save the student</li>
                <li><strong>Repeat</strong> for all students in your class</li>
            </ol>

            <h2>Students in Excel</h2>
            <p>You can type or paste all students of a class at once in Excel.</p>
            <p><strong>A new class:</strong></p>
            <ol>
                <li><strong>Click "New Class from Excel"</strong> on the Home tab</li>
                <li><strong>Click "Create Empty Spreadsheet"</strong>, and type or paste your students in Excel, one per row</li>
                <li><strong>Save the file in Excel</strong>, go back to the app and click "Create Class"</li>
            </ol>
            <p><strong>A class that you already have</strong>, also one imported from HTML:</p>
            <ol>
                <li><strong>Click "Open Spreadsheet"</strong> above the list of students. The app creates the spreadsheet if there is none yet</li>
                <li><strong>Change the students in Excel</strong> and save the file there</li>
                <li><strong>Go back to the app.</strong> It shows what was changed, and changes the class if you say yes</li>
            </ol>
            <ul>
                <li>Every student needs at least a name, a surname or a preferred name</li>
                <li>The photo path is optional. In Windows, right-click the photo (with Shift), choose "Copy as path" and paste it into the cell</li>
                <li>Students who stay in the class keep their seats. If you remove a row, the student leaves the class</li>
                <li>Leave the column "Student ID" as it is. The app finds the students again with it</li>
            </ul>

            <div class="tip">
                <strong>Tips for adding photos:</strong><br>
                • Use common image formats (JPG, PNG, etc.)<br>
                • Photos will be automatically resized to fit seats<br>
                • You can add photos later or use the auto-assign feature
            </div>

            <h2>Auto-Assigning Photos from a Folder</h2>
            <p>If you have student photos in a folder:</p>
            <ol>
                <li><strong>Click "Browse Folder"</strong> in the Photo Settings section</li>
                <li><strong>Select the folder</strong> containing your student photos</li>
                <li><strong>Click "Auto-assign Photos"</strong></li>
                <li>The system will try to match photos to students based on their school ID or name</li>
                <li>Students without a matching photo keep the photo they have</li>
            </ol>

            <p><strong>Photo naming conventions that work:</strong></p>
            <ul>
                <li><code>SchoolID.jpg</code></li>
                <li><code>FirstName_LastName.jpg</code></li>
                <li><code>LastName_FirstName.jpg</code></li>
                <li><code>"First Name Last Name.jpg"</code></li>
                <li><code>FirstNameLastName.jpg</code></li>
            </ul>

            <h2>Arranging Students in Seats</h2>
            <h3>Manual Assignment</h3>
            <ol>
                <li><strong>Drag and drop:</strong> Drag a student from the list, or from another seat, to any seat</li>
                <li><strong>Click to move:</strong>
                    <ul>
                        <li>Click on a student in the list or on a seat to select them</li>
                        <li>Click on a seat to move them there</li>
                    </ul>
                </li>
                <li><strong>If the seat is taken:</strong> two seated students swap places. A student who had no seat takes the place, and the other one stays in the class without a seat</li>
                <li><strong>Empty a seat:</strong> Right-click it and choose "Remove from Seating Plan". The student stays in the class</li>
                <li><strong>Take a change back:</strong> Click "Undo" or press Ctrl+Z. "Redo" or Ctrl+Y makes it again. This works for the seating and the desks as long as the class is open, but not for adding, editing or removing students</li>
            </ol>
            <p>Dragging moves students while "Students" is chosen above the room. If a desk moves instead, click "Students".</p>

            <h3>Zoom</h3>
            <ul>
                <li><strong>Whole Class:</strong> Shows all seats at once, and keeps doing so when you change the size of the window</li>
                <li><strong>Zoom in or out:</strong> Use the slider, "+" and "−", or hold Ctrl and turn the mouse wheel over a seat. The PDF does not change</li>
            </ul>

            <h3>Random Assignment</h3>
            <ol>
                <li><strong>Click "Random Arrangement"</strong> to automatically shuffle all students. If someone is already seated, the app asks first</li>
                <li>This works best when you have fewer students than available seats</li>
            </ol>

            <h2>Editing the Room</h2>
            <p>Click "Desks" above the room to place the desks as they really stand, for example in islands. Every change is saved at once, and "Undo" takes it back:</p>
            <ol>
                <li><strong>Start from a layout:</strong> Choose rows, pairs, islands, a U-shape or an n-shape and click "Use This Layout". Or copy the room of another class</li>
                <li><strong>Set the room size:</strong> Up to 50 desks wide and deep. The PDF, and the room while you move students, show only the part with desks in it</li>
                <li><strong>Move desks:</strong> Drag a desk, or use the arrow keys. Desks snap into place in steps of half a desk, rotated desks in finer steps</li>
                <li><strong>Move an island:</strong> Double-click one of its desks to select all of it, then drag it. Or drag a frame around the desks</li>
                <li><strong>Rotate desks:</strong> Select a desk or an island and drag the round arrow above it. It turns in steps of 15 degrees. Or click "Rotate Left" or "Rotate Right", or press Shift+R or R. For a slanted island, place its desks side by side first, then rotate all of it</li>
                <li><strong>Add a desk:</strong> Double-click the floor, or click "Add Desk"</li>
                <li><strong>Remove desks:</strong> Select them and press Delete. The app asks before anyone loses a seat</li>
                <li><strong>Click "Students"</strong> when the room is finished. Students stay at their desk, and the PDF shows the same room</li>
            </ol>

            <h2>Opening Existing Classes</h2>
            <h3>From the Home Tab</h3>
            <ul>
                <li><strong>Click on any class</strong> in the "Recent Classes" list</li>
                <li>Classes show the number of students enrolled</li>
            </ul>

            <h3>Using the Menu</h3>
            <ol>
                <li><strong>Go to File &gt; Open Class</strong></li>
                <li><strong>Select a class</strong> from the dropdown list</li>
                <li>The class will open in a new tab</li>
            </ol>

            <h2>Importing Classes from HTML Files</h2>
            <p>This feature allows you to import student data from HTML files (useful for school information systems):</p>
            <ol>
                <li><strong>Click "Import Class from HTML"</strong> on the Home tab</li>
                <li><strong>Browse and select your HTML file</strong></li>
                <li><strong>Choose which class to import</strong> from the list that appears</li>
                <li><strong>Review the preview</strong> showing student count and suggested grid size</li>
                <li><strong>Click "Import Class"</strong> to create the new class with student data</li>
                <li>If there is already a class with this name, the app asks before it replaces the students, seating plan and room</li>
            </ol>

            <div class="tip">
                <strong>What gets imported:</strong><br>
                • Student names (first name, surname, preferred name)<br>
                • School ID numbers<br>
                • Photo paths (if included in the HTML)<br>
                • The system automatically calculates optimal seating layout
            </div>

            <h2>Managing Your Classes</h2>
            <h3>Renaming a Class</h3>
            <ol>
                <li><strong>Click "Rename Class"</strong> in any open class tab</li>
                <li><strong>Enter the new name</strong> (same naming rules as creating)</li>
                <li><strong>Confirm</strong> - the tab and all associated files will be updated</li>
            </ol>

            <h3>Deleting a Class</h3>
            <ol>
                <li><strong>Use File &gt; Delete Class</strong> from the menu</li>
                <li><strong>Select the class</strong> you want to remove</li>
                <li><strong>Confirm deletion</strong> - this action cannot be undone</li>
            </ol>

            <div class="warning">
                <strong>Saving Your Work:</strong><br>
                • All changes are saved automatically<br>
                • Use File &gt; Save All Classes to manually save everything<br>
                • Class data is stored in the "classes" folder next to the program. Copy this folder to make a backup
            </div>

            <h2>Exporting Seating Plans</h2>
            <ol>
                <li><strong>Click "Export to PDF"</strong> in any class tab</li>
                <li><strong>Choose the page:</strong> Portrait, landscape, or automatic for the largest seats. A3 paper suits large rooms</li>
                <li><strong>Choose where to save</strong> the PDF file</li>
                <li><strong>The PDF includes:</strong>
                    <ul>
                        <li>Class name as title</li>
                        <li>Student photos (if available)</li>
                        <li>Student names, with the preferred name in brackets</li>
                        <li>Seat numbers for empty seats</li>
                    </ul>
                </li>
            </ol>

            <h2>Tips for Best Results</h2>
            <div class="tip">
                <strong>When adding students:</strong><br>
                • Fill in preferred names if students go by nicknames<br>
                • Preferred names appear in brackets after the full name<br>
                • Both first names and preferred names are saved for record-keeping
            </div>

            <div class="tip">
                <strong>For photo management:</strong><br>
                • Organize photos in a dedicated folder before importing<br>
                • Use consistent naming conventions<br>
                • Keep photo file sizes reasonable for better performance
            </div>

            <div class="tip">
                <strong>For classroom layout:</strong><br>
                • Match your grid size to your actual classroom<br>
                • Leave some empty seats for flexibility<br>
                • Use the random arrangement feature to try different configurations
            </div>

            <div class="tip">
                <strong>General workflow:</strong><br>
                1. Create class and set up grid<br>
                2. Add all students with photos<br>
                3. Arrange seating as needed<br>
                4. Export PDF for reference<br>
                5. Adjust arrangements throughout the term as needed
            </div>

            <p><em>The application remembers all your work automatically, so you can close and reopen classes anytime without losing data.</em></p>
        </body>
        </html>
        """
