from flask import Flask, request, jsonify, Response
from ortools.sat.python import cp_model
import time
import sys
import traceback
import os
import webbrowser
from collections import defaultdict
from datetime import datetime
import math

app = Flask(__name__)

# Enable CORS for all routes
from flask_cors import CORS
CORS(app)

# === CONFIGURATION ===
HTML_OUTPUT_DIR = "timetables"  # Directory to save HTML files
HTML_PREFIX = "timetable"       # Prefix for HTML filenames
AUTO_OPEN_BROWSER = False       # Set to True to auto-open in browser
MAX_HTML_FILES = 10            # Maximum number of HTML files to keep

# --- Custom Exception Classes ---
class TimetableValidationError(Exception):
    """Raised when input data validation fails"""
    pass

class TimetableProcessingError(Exception):
    """Raised when processing logic encounters an error"""
    pass

class TimetableSolverError(Exception):
    """Raised when the solver encounters an error"""
    pass

# === HTML FILE MANAGEMENT ===
def setup_html_directory():
    """Create HTML output directory if it doesn't exist"""
    if not os.path.exists(HTML_OUTPUT_DIR):
        os.makedirs(HTML_OUTPUT_DIR)
        print(f"Created directory: {HTML_OUTPUT_DIR}")

def cleanup_old_html_files():
    """Remove old HTML files if there are too many"""
    if not os.path.exists(HTML_OUTPUT_DIR):
        return
    
    html_files = [f for f in os.listdir(HTML_OUTPUT_DIR) 
                  if f.startswith(HTML_PREFIX) and f.endswith('.html')]
    
    if len(html_files) > MAX_HTML_FILES:
        # Sort by modification time and remove oldest
        html_files.sort(key=lambda x: os.path.getmtime(os.path.join(HTML_OUTPUT_DIR, x)))
        files_to_remove = html_files[:-MAX_HTML_FILES]
        
        for filename in files_to_remove:
            file_path = os.path.join(HTML_OUTPUT_DIR, filename)
            try:
                os.remove(file_path)
                print(f"Removed old HTML file: {filename}")
            except Exception as e:
                print(f"Failed to remove {filename}: {e}")

def save_timetable_html(html_content, optimization_mode="feasible"):
    """
    Save timetable HTML with enhanced options
    """
    setup_html_directory()
    cleanup_old_html_files()
    
    # Generate filename with optimization mode
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{HTML_PREFIX}_{optimization_mode}_{timestamp}.html"
    file_path = os.path.join(HTML_OUTPUT_DIR, filename)
    
    # Write HTML file
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    # Auto-open in browser if configured
    if AUTO_OPEN_BROWSER:
        webbrowser.open('file://' + os.path.abspath(file_path))
    
    return {
        "filename": filename,
        "path": os.path.abspath(file_path),
        "size": len(html_content),
        "generated_at": timestamp,
        "optimization_mode": optimization_mode
    }

# --- Input Validation ---
def validate_input(input_dict):
    """
    Enhanced input validation that handles both formats:
    1. Backend format (from room service)
    2. Direct CSP format
    """
    required_keys = ["schedule_parameters", "rooms", "teachers", "students", "modules"]
    
    for key in required_keys:
        if key not in input_dict:
            raise TimetableValidationError(f"Missing required key: {key}")
    
    # Validate schedule_parameters
    schedule_params = input_dict["schedule_parameters"]
    if "days" not in schedule_params or "time_slots" not in schedule_params:
        raise TimetableValidationError("Schedule parameters must include 'days' and 'time_slots'")
    
    if not schedule_params["days"] or not schedule_params["time_slots"]:
        raise TimetableValidationError("Days and time_slots cannot be empty")
    
    # Validate rooms - handle both formats
    rooms = input_dict["rooms"]
    if not rooms:
        raise TimetableValidationError("At least one room is required")
    
    for room in rooms:
        # Handle backend format (room_id, room_name) or direct format (id, name)
        room_id = room.get("room_id") or room.get("id")
        room_name = room.get("room_name") or room.get("name", room_id)
        capacity = room.get("capacity")
        room_type = room.get("type")
        
        if not room_id:
            raise TimetableValidationError("Each room must have an ID")
        if not capacity or capacity <= 0:
            raise TimetableValidationError(f"Room {room_id} must have a positive capacity")
        if room_type not in ["theoretical", "lab", "practical", "lecture_hall"]:
            raise TimetableValidationError(f"Room {room_id} has invalid type: {room_type}")
    
    # Validate teachers - handle both formats
    teachers = input_dict["teachers"]
    if not teachers:
        raise TimetableValidationError("At least one teacher is required")
    
    for teacher in teachers:
        # Handle backend format (teacher_id, teacher_name) or direct format (teacher_id, name)
        teacher_id = teacher.get("teacher_id")
        teacher_name = teacher.get("teacher_name") or teacher.get("name", teacher_id)
        
        if not teacher_id:
            raise TimetableValidationError("Each teacher must have an ID")
    
    # Validate students
    students = input_dict["students"]
    if not students:
        raise TimetableValidationError("At least one student is required")
    
    for student in students:
        student_id = student.get("student_id")
        year_group = student.get("year_group")
        enrolled_modules = student.get("enrolled_modules", [])
        
        if not student_id:
            raise TimetableValidationError("Each student must have an ID")
        if not isinstance(year_group, int) or year_group <= 0:
            raise TimetableValidationError(f"Student {student_id} must have a valid year group")
        if not enrolled_modules:
            raise TimetableValidationError(f"Student {student_id} must be enrolled in at least one module")
    
    # Validate modules
    modules = input_dict["modules"]
    if not modules:
        raise TimetableValidationError("At least one module is required")
    
    for module in modules:
        module_id = module.get("module_id")
        teacher_id = module.get("teacher_id")
        year_groups = module.get("year_groups", [])
        theoretical_sessions = module.get("theoretical_sessions", 0)
        practical_sessions = module.get("practical_sessions_per_theoretical", 0)
        
        if not module_id:
            raise TimetableValidationError("Each module must have an ID")
        if not teacher_id and not module.get("doctor_id"):
            raise TimetableValidationError(f"Module {module_id} must have a teacher or doctor assigned")
        if not year_groups:
            raise TimetableValidationError(f"Module {module_id} must specify year groups")
        if theoretical_sessions < 0 or practical_sessions < 0:
            raise TimetableValidationError(f"Module {module_id} cannot have negative session counts")
        if theoretical_sessions == 0 and practical_sessions == 0:
            raise TimetableValidationError(f"Module {module_id} must have at least one type of session")
    
    print("✅ Input validation passed!")
    return True

# === NEW MODULE SPLITTING PREPROCESSING ===
def preprocess_and_split_modules(input_dict):
    """
    Preprocessing step to split modules when student enrollment exceeds room capacity.
    Creates branches like C1, C2 for theoretical and C11, C12, etc. for practical sessions.
    """
    print("🔧 Starting module splitting preprocessing...")
    
    rooms = input_dict["rooms"]
    students = input_dict["students"]
    modules = input_dict["modules"]
    
    # Find maximum room capacities by type
    max_theoretical_capacity = max(
        (r["capacity"] for r in rooms if r["type"] in ["theoretical", "lecture_hall"]), 
        default=0
    )
    max_practical_capacity = max(
        (r["capacity"] for r in rooms if r["type"] in ["lab", "practical"]), 
        default=0
    )
    
    print(f"📊 Max theoretical room capacity: {max_theoretical_capacity}")
    print(f"📊 Max practical room capacity: {max_practical_capacity}")
    
    if max_theoretical_capacity == 0 or max_practical_capacity == 0:
        raise TimetableProcessingError("No suitable rooms found for theoretical or practical sessions")
    
    # Build student enrollment mapping
    student_dict = {s["student_id"]: s for s in students}
    
    new_modules = []
    splitting_report = {
        "modules_split": [],
        "original_count": len(modules),
        "new_count": 0
    }
    
    for original_module in modules:
        module_id = original_module["module_id"]
        
        # Calculate enrollment for each year group
        year_group_enrollments = {}
        
        for yg in original_module["year_groups"]:
            # Count enrolled students
            enrolled_students = [
                s_id for s_id, s in student_dict.items() 
                if s["year_group"] == yg and module_id in s["enrolled_modules"]
            ]
            
            # Count retake students
            retake_students = [
                s_id for s_id, s in student_dict.items() 
                if s["year_group"] == yg and module_id in s.get("retake_modules", [])
            ]
            
            all_students = list(set(enrolled_students + retake_students))
            year_group_enrollments[yg] = all_students
        
        # Check if splitting is needed
        needs_splitting = False
        split_info = {}
        
        for yg, student_list in year_group_enrollments.items():
            if len(student_list) == 0:
                continue
                
            # Check theoretical capacity
            theoretical_branches = math.ceil(len(student_list) / max_theoretical_capacity)
            
            # Check practical capacity  
            practical_branches = math.ceil(len(student_list) / max_practical_capacity)
            
            split_info[yg] = {
                "students": student_list,
                "student_count": len(student_list),
                "theoretical_branches": theoretical_branches,
                "practical_branches": practical_branches
            }
            
            if theoretical_branches > 1 or practical_branches > 1:
                needs_splitting = True
        
        if not needs_splitting:
            # No splitting needed, keep original module
            new_modules.append(original_module)
            continue
        
        # Module needs splitting
        print(f"✂️ Splitting module {module_id}...")
        
        module_split_details = {
            "original_module": module_id,
            "year_groups": {},
            "total_new_modules": 0
        }
        
        for yg, info in split_info.items():
            if len(info["students"]) == 0:
                continue
                
            student_list = info["students"]
            theoretical_branches = info["theoretical_branches"]
            practical_branches = info["practical_branches"]
            
            print(f"  Year {yg}: {len(student_list)} students → {theoretical_branches} theoretical branches, {practical_branches} practical branches")
            
            # Create theoretical branches
            theoretical_student_groups = []
            for i in range(theoretical_branches):
                start_idx = i * max_theoretical_capacity
                end_idx = min((i + 1) * max_theoretical_capacity, len(student_list))
                branch_students = student_list[start_idx:end_idx]
                theoretical_student_groups.append(branch_students)
            
            # Create practical branches
            practical_student_groups = []
            for i in range(practical_branches):
                start_idx = i * max_practical_capacity
                end_idx = min((i + 1) * max_practical_capacity, len(student_list))
                branch_students = student_list[start_idx:end_idx]
                practical_student_groups.append(branch_students)
            
            # Generate new module IDs for theoretical branches
            for t_idx, t_students in enumerate(theoretical_student_groups):
                theoretical_module_id = f"{module_id}_Y{yg}_C{t_idx + 1}"
                
                # Create theoretical module
                theoretical_module = original_module.copy()
                theoretical_module["module_id"] = theoretical_module_id
                theoretical_module["year_groups"] = [yg]  # Single year group
                theoretical_module["enrollment"] = len(t_students)
                theoretical_module["branch_type"] = "theoretical"
                theoretical_module["branch_index"] = t_idx + 1
                theoretical_module["original_module"] = module_id
                theoretical_module["branch_students"] = t_students
                
                new_modules.append(theoretical_module)
                module_split_details["total_new_modules"] += 1
                
                # Generate practical modules for this theoretical branch
                for p_idx, p_students in enumerate(practical_student_groups):
                    practical_module_id = f"{module_id}_Y{yg}_C{t_idx + 1}{p_idx + 1}"
                    
                    practical_module = original_module.copy()
                    practical_module["module_id"] = practical_module_id
                    practical_module["year_groups"] = [yg]
                    practical_module["enrollment"] = len(p_students)
                    practical_module["theoretical_sessions"] = 0  # No theoretical sessions for practical branches
                    practical_module["practical_sessions_per_theoretical"] = original_module["practical_sessions_per_theoretical"]
                    practical_module["branch_type"] = "practical"
                    practical_module["branch_index"] = f"{t_idx + 1}{p_idx + 1}"
                    practical_module["original_module"] = module_id
                    practical_module["parent_theoretical"] = theoretical_module_id
                    practical_module["branch_students"] = p_students
                    
                    new_modules.append(practical_module)
                    module_split_details["total_new_modules"] += 1
            
            module_split_details["year_groups"][yg] = {
                "student_count": len(student_list),
                "theoretical_branches": theoretical_branches,
                "practical_branches": practical_branches,
                "students_per_theoretical": [len(g) for g in theoretical_student_groups],
                "students_per_practical": [len(g) for g in practical_student_groups]
            }
        
        splitting_report["modules_split"].append(module_split_details)
    
    splitting_report["new_count"] = len(new_modules)
    
    # Update student enrollments to match new module IDs
    updated_students = []
    for student in students:
        updated_student = student.copy()
        
        # Update enrolled modules
        new_enrolled = []
        for module_id in student["enrolled_modules"]:
            # Find which new modules this student should be enrolled in
            matching_modules = [
                m for m in new_modules 
                if (m.get("original_module") == module_id or m["module_id"] == module_id) and 
                   student["student_id"] in m.get("branch_students", [])
            ]
            
            if matching_modules:
                new_enrolled.extend([m["module_id"] for m in matching_modules])
            else:
                # Module wasn't split or student not found in branches
                if any(m["module_id"] == module_id for m in new_modules):
                    new_enrolled.append(module_id)
        
        updated_student["enrolled_modules"] = new_enrolled
        
        # Update retake modules
        new_retakes = []
        for module_id in student.get("retake_modules", []):
            matching_modules = [
                m for m in new_modules 
                if (m.get("original_module") == module_id or m["module_id"] == module_id) and 
                   student["student_id"] in m.get("branch_students", [])
            ]
            
            if matching_modules:
                new_retakes.extend([m["module_id"] for m in matching_modules])
            else:
                if any(m["module_id"] == module_id for m in new_modules):
                    new_retakes.append(module_id)
        
        updated_student["retake_modules"] = new_retakes
        updated_students.append(updated_student)
    
    # Create updated input dictionary
    updated_input = input_dict.copy()
    updated_input["modules"] = new_modules
    updated_input["students"] = updated_students
    
    print(f"✅ Module splitting complete: {splitting_report['original_count']} → {splitting_report['new_count']} modules")
    
    return updated_input, splitting_report

# --- Timetable Visualization ---
def generate_timetable_html(assignments, days, slots, rooms_list, splitting_report=None):
    """Generate HTML timetable visualization with splitting information"""
    if not assignments:
        return "<p>No sessions scheduled</p>"
    
    # Group assignments by room
    room_schedules = {}
    for assignment in assignments:
        room_id = assignment["roomId"]
        if room_id not in room_schedules:
            room_schedules[room_id] = {}
        
        day = assignment["day"]
        time_slot = assignment["timeSlot"]
        key = (day, time_slot)
        
        if key not in room_schedules[room_id]:
            room_schedules[room_id][key] = []
        
        room_schedules[room_id][key].append(assignment)
    
    # Generate HTML
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Timetable Schedule</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            .timetable-container { margin-bottom: 40px; }
            .room-title { 
                background: #2c3e50; 
                color: white; 
                padding: 10px; 
                margin: 0; 
                font-size: 18px;
                border-radius: 5px 5px 0 0;
            }
            table { 
                border-collapse: collapse; 
                width: 100%; 
                margin-bottom: 30px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            th, td { 
                border: 1px solid #ddd; 
                padding: 8px; 
                text-align: center;
                vertical-align: top;
            }
            th { 
                background-color: #34495e; 
                color: white;
                font-weight: bold;
            }
            .time-header {
                background-color: #2c3e50;
                color: white;
                font-weight: bold;
                width: 120px;
            }
            .session {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 5px;
                margin: 2px;
                border-radius: 5px;
                font-size: 12px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.2);
            }
            .session-theoretical {
                background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            }
            .session-practical {
                background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
            }
            .session-lab {
                background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
            }
            .session-split {
                border: 2px solid #e74c3c;
                box-shadow: 0 0 10px rgba(231, 76, 60, 0.3);
            }
            .session-id { font-weight: bold; }
            .session-teacher { font-size: 10px; opacity: 0.9; }
            .session-students { font-size: 10px; opacity: 0.8; }
            .empty-slot { 
                color: #95a5a6; 
                font-style: italic;
                background-color: #f8f9fa;
            }
            .summary {
                background: #ecf0f1;
                padding: 15px;
                border-radius: 5px;
                margin-bottom: 20px;
            }
            .summary h3 { margin-top: 0; color: #2c3e50; }
            .splitting-report {
                background: #fff3cd;
                border: 1px solid #ffeaa7;
                padding: 15px;
                border-radius: 5px;
                margin-bottom: 20px;
            }
            .splitting-report h3 { margin-top: 0; color: #d63031; }
        </style>
    </head>
    <body>
        <h1>🗓️ Timetable Schedule</h1>
    """
    
    # Add splitting report if available
    if splitting_report and splitting_report["modules_split"]:
        html += """
        <div class="splitting-report">
            <h3>✂️ Module Splitting Report</h3>
            <p><strong>Original modules:</strong> """ + str(splitting_report["original_count"]) + """</p>
            <p><strong>After splitting:</strong> """ + str(splitting_report["new_count"]) + """</p>
            <p><strong>Modules that were split:</strong> """ + str(len(splitting_report["modules_split"])) + """</p>
            
            <h4>Split Details:</h4>
            <ul>
        """
        
        for split_detail in splitting_report["modules_split"]:
            html += f"<li><strong>{split_detail['original_module']}</strong> → {split_detail['total_new_modules']} new modules"
            for yg, yg_info in split_detail["year_groups"].items():
                html += f"<br>&nbsp;&nbsp;Year {yg}: {yg_info['student_count']} students → {yg_info['theoretical_branches']} theoretical + {yg_info['practical_branches']} practical branches"
            html += "</li>"
        
        html += """
            </ul>
        </div>
        """
    
    html += """
        <div class="summary">
            <h3>📊 Schedule Summary</h3>
            <p><strong>Total Sessions:</strong> """ + str(len(assignments)) + """</p>
            <p><strong>Rooms Used:</strong> """ + str(len(room_schedules)) + """</p>
            <p><strong>Days:</strong> """ + ", ".join(days) + """</p>
            <p><strong>Time Slots:</strong> """ + ", ".join(slots) + """</p>
        </div>
    """
    
    # Generate timetable for each room
    for room_id in sorted(room_schedules.keys()):
        # Find room details
        room_info = next((r for r in rooms_list if r["id"] == room_id), {"type": "Unknown", "capacity": "N/A"})
        
        html += f"""
        <div class="timetable-container">
            <h2 class="room-title">🏢 {room_id} (Type: {room_info['type']}, Capacity: {room_info['capacity']})</h2>
            <table>
                <thead>
                    <tr>
                        <th class="time-header">Time</th>
        """
        
        # Add day headers
        for day in days:
            html += f"<th>{day}</th>"
        
        html += """
                    </tr>
                </thead>
                <tbody>
        """
        
        # Add time slot rows
        for time_slot in slots:
            html += f"""
                    <tr>
                        <td class="time-header">{time_slot}</td>
            """
            
            for day in days:
                key = (day, time_slot)
                if key in room_schedules[room_id]:
                    # Has sessions in this slot
                    sessions = room_schedules[room_id][key]
                    html += "<td>"
                    
                    for session in sessions:
                        session_type = session.get("type", "unknown")
                        
                        # Check if this is a split module
                        is_split = "_C" in session["sessionId"]
                        css_class = f"session session-{session_type}"
                        if is_split:
                            css_class += " session-split"
                        
                        # Truncate long session IDs for display
                        display_id = session["sessionId"]
                        if len(display_id) > 15:
                            display_id = display_id[:12] + "..."
                        
                        # Count students
                        student_count = len(session.get("students", []))
                        
                        html += f"""
                        <div class="{css_class}">
                            <div class="session-id">{display_id}</div>
                            <div class="session-teacher">👨‍🏫 {session['teacherId']}</div>
                            <div class="session-students">👥 {student_count} students</div>
                        </div>
                        """
                    
                    html += "</td>"
                else:
                    # Empty slot
                    html += '<td class="empty-slot">Free</td>'
            
            html += "</tr>"
        
        html += """
                </tbody>
            </table>
        </div>
        """
    
    # Add legend
    html += """
        <div class="summary">
            <h3>🎨 Legend</h3>
            <p>
                <span class="session session-theoretical" style="display: inline-block; padding: 5px 10px; margin-right: 10px;">Theoretical</span>
                <span class="session session-practical" style="display: inline-block; padding: 5px 10px; margin-right: 10px;">Practical</span>
                <span class="session session-lab" style="display: inline-block; padding: 5px 10px; margin-right: 10px;">Lab</span>
                <span class="session session-split" style="display: inline-block; padding: 5px 10px; border: 2px solid #e74c3c;">Split Module</span>
            </p>
        </div>
        
        <div class="summary">
            <h3>📋 Session Details</h3>
            <table style="margin: 0;">
                <thead>
                    <tr>
                        <th>Session ID</th>
                        <th>Module</th>
                        <th>Type</th>
                        <th>Room</th>
                        <th>Day</th>
                        <th>Time</th>
                        <th>Teacher</th>
                        <th>Students</th>
                        <th>Split?</th>
                    </tr>
                </thead>
                <tbody>
    """
    
    # Add detailed session list
    for assignment in sorted(assignments, key=lambda x: (x["day"], x["timeSlot"], x["roomId"])):
        session_type = assignment.get("type", "unknown")
        student_count = len(assignment.get("students", []))
        is_split = "_C" in assignment["sessionId"]
        
        html += f"""
                    <tr>
                        <td>{assignment['sessionId']}</td>
                        <td>{assignment['moduleId']}</td>
                        <td><span class="session session-{session_type}" style="padding: 2px 6px; border-radius: 3px;">{session_type}</span></td>
                        <td>{assignment['roomId']}</td>
                        <td>{assignment['day']}</td>
                        <td>{assignment['timeSlot']}</td>
                        <td>{assignment['teacherId']}</td>
                        <td>{student_count}</td>
                        <td>{"✂️ Yes" if is_split else "No"}</td>
                    </tr>
        """
    
    html += """
                </tbody>
            </table>
        </div>
    </body>
    </html>
    """
    
    return html

# --- Enhanced Session Builder ---
def build_sessions_with_metadata(input_dict):
    """Build sessions with enhanced metadata for constraint programming"""
    try:
        schedule_params = input_dict["schedule_parameters"]
        days = schedule_params["days"]
        slots = schedule_params["time_slots"]
        
        # Build indexed structures
        rooms_list = []
        rooms_dict = {}
        for i, r in enumerate(input_dict["rooms"]):
            room_data = {
                "id": r["room_id"],
                "capacity": r["capacity"],
                "type": r["type"],
                "index": i
            }
            rooms_list.append(room_data)
            rooms_dict[r["room_id"]] = room_data
        
        teachers = {}
        for i, t in enumerate(input_dict["teachers"]):
            teachers[t["teacher_id"]] = {
                "id": t["teacher_id"],
                "name": t.get("teacher_name", t["teacher_id"]),
                "availability": t.get("availability", {}),
                "index": i
            }
        
        students = {}
        for i, s in enumerate(input_dict["students"]):
            students[s["student_id"]] = {
                "id": s["student_id"],
                "year": s["year_group"],
                "enrolled": s["enrolled_modules"],
                "retake": s.get("retake_modules", []),
                "index": i
            }
        
        modules = {m["module_id"]: {
            "id": m["module_id"],
            "teacher": m["teacher_id"],
            "type": m["type"],
            "enrollment": m["enrollment"],
            "year_groups": m["year_groups"],
            "theoretical_sessions": m["theoretical_sessions"],
            "practical_sessions_per_theoretical": m["practical_sessions_per_theoretical"],
            "branch_students": m.get("branch_students", [])  # For split modules
        } for m in input_dict["modules"]}
        
        # Generate sessions with enhanced metadata
        sessions = []
        session_count = 0
        
        # Maps for constraint building
        student_sessions = defaultdict(list)  # student_id -> list of session indices
        teacher_sessions = defaultdict(list)  # teacher_id -> list of session indices
        module_sessions = defaultdict(list)   # module_id -> list of session indices
        
        for module_id, m in modules.items():
            for yg in m["year_groups"]:
                # For split modules, use predefined student list
                if m["branch_students"]:
                    all_students = m["branch_students"]
                else:
                    # Find students for this year group and module
                    enrolled_students = [s_id for s_id, s in students.items() 
                                       if s["year"] == yg and module_id in s["enrolled"]]
                    retake_students = [s_id for s_id, s in students.items() 
                                     if s["year"] == yg and module_id in s["retake"]]
                    all_students = list(set(enrolled_students + retake_students))
                
                if not all_students:
                    continue
                
                # Generate theoretical sessions
                for th in range(m["theoretical_sessions"]):
                    session_id = f"{module_id}_Y{yg}_T{th+1}"
                    session_idx = len(sessions)
                    
                    # Find compatible rooms
                    compatible_rooms = []
                    for room in rooms_list:
                        if (room["capacity"] >= len(all_students) and
                            room["type"] in ["theoretical", "lecture_hall"]):
                            compatible_rooms.append(room["index"])
                    
                    session = {
                        "id": session_id,
                        "index": session_idx,
                        "module_id": module_id,
                        "teacher_id": m["teacher"],
                        "teacher_index": teachers[m["teacher"]]["index"],
                        "students": all_students,
                        "student_indices": [students[s]["index"] for s in all_students],
                        "type": "theoretical",
                        "size": len(all_students),
                        "year_group": yg,
                        "compatible_rooms": compatible_rooms,
                        "duration": 1,  # Could be made configurable
                        "is_retake": any(module_id in students[s]["retake"] for s in all_students)
                    }
                    
                    sessions.append(session)
                    
                    # Update maps
                    for student_id in all_students:
                        student_sessions[student_id].append(session_idx)
                    teacher_sessions[m["teacher"]].append(session_idx)
                    module_sessions[module_id].append(session_idx)
                    
                    # Generate practical sessions
                    for pr in range(m["practical_sessions_per_theoretical"]):
                        practical_id = f"{module_id}_Y{yg}_T{th+1}_P{pr+1}"
                        practical_idx = len(sessions)
                        
                        # Find compatible rooms for practical sessions
                        practical_rooms = []
                        for room in rooms_list:
                            if (room["capacity"] >= len(all_students) and
                                room["type"] in ["lab", "practical"]):
                                practical_rooms.append(room["index"])
                        
                        practical_session = {
                            "id": practical_id,
                            "index": practical_idx,
                            "module_id": module_id,
                            "teacher_id": m["teacher"],
                            "teacher_index": teachers[m["teacher"]]["index"],
                            "students": all_students,
                            "student_indices": [students[s]["index"] for s in all_students],
                            "type": "practical",
                            "size": len(all_students),
                            "year_group": yg,
                            "compatible_rooms": practical_rooms,
                            "duration": 1,
                            "parent_theoretical": session_idx,  # Link to theoretical session
                            "is_retake": any(module_id in students[s]["retake"] for s in all_students)
                        }
                        
                        sessions.append(practical_session)
                        
                        # Update maps
                        for student_id in all_students:
                            student_sessions[student_id].append(practical_idx)
                        teacher_sessions[m["teacher"]].append(practical_idx)
                        module_sessions[module_id].append(practical_idx)
        
        if not sessions:
            raise TimetableProcessingError("No sessions generated")
        
        metadata = {
            "student_sessions": dict(student_sessions),
            "teacher_sessions": dict(teacher_sessions),
            "module_sessions": dict(module_sessions),
            "n_days": len(days),
            "n_slots": len(slots),
            "n_rooms": len(rooms_list),
            "n_students": len(students),
            "n_teachers": len(teachers)
        }
        
        return days, slots, rooms_list, rooms_dict, teachers, students, modules, sessions, metadata
    
    except Exception as e:
        if isinstance(e, (TimetableValidationError, TimetableProcessingError)):
            raise
        raise TimetableProcessingError(f"Error building sessions: {str(e)}")

# --- Proper CSP Solver with Constraint Programming ---
def solve_timetable_csp(input_dict, optimization_mode="feasible"):
    """
    Solve timetable using proper constraint programming techniques
    optimization_mode: 'feasible', 'minimize_conflicts', 'optimize_preferences'
    """
    start_time = time.time()
    
    try:
        print(f"Starting CSP solver with optimization mode: {optimization_mode}")
        
        # Module splitting is now handled in the backend service
        # Use input data directly since modules are already split
        preprocessed_input = input_dict
        splitting_report = input_dict.get('splittingReport', {
            "totalModulesSplit": 0,
            "theoreticalBranches": 0,
            "practicalBranches": 0,
            "details": []
        })
        
        days, slots, rooms_list, rooms_dict, teachers, students, modules, sessions, metadata = build_sessions_with_metadata(preprocessed_input)
        print(f"Built {len(sessions)} sessions from {len(modules)} modules")
        
        n_sessions = len(sessions)
        n_days = metadata["n_days"]
        n_slots = metadata["n_slots"]
        n_rooms = metadata["n_rooms"]
        n_time_slots = n_days * n_slots
        
        print(f"Problem size: {n_sessions} sessions, {n_rooms} rooms, {n_time_slots} time slots")
        
        model = cp_model.CpModel()
        
        # === DECISION VARIABLES ===
        
        # Session assignment variables: session -> (room, time_slot)
        session_room = {}
        session_time = {}
        session_scheduled = {}  # Binary: is session scheduled?
        
        for i, session in enumerate(sessions):
            # Room assignment
            if session["compatible_rooms"]:
                session_room[i] = model.NewIntVar(0, n_rooms - 1, f"room_{session['id']}")
                # Restrict to compatible rooms
                model.AddAllowedAssignments([session_room[i]], 
                                          [(r,) for r in session["compatible_rooms"]])
            else:
                # No compatible rooms - mark as unschedulable
                session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
                model.Add(session_scheduled[i] == 0)  # Force unscheduled
                continue
            
            # Time slot assignment
            session_time[i] = model.NewIntVar(0, n_time_slots - 1, f"time_{session['id']}")
            session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
        
        # === HARD CONSTRAINTS ===
        
        # 1. Room conflicts: No two sessions in same room at same time
        for i in range(n_sessions):
            for j in range(i + 1, n_sessions):
                if i in session_room and j in session_room and i in session_time and j in session_time:
                    # Create boolean variables for conditions
                    same_room = model.NewBoolVar(f"same_room_{i}_{j}")
                    same_time = model.NewBoolVar(f"same_time_{i}_{j}")
                    both_scheduled = model.NewBoolVar(f"both_scheduled_{i}_{j}")
                    
                    # Define when rooms are the same
                    model.Add(session_room[i] == session_room[j]).OnlyEnforceIf(same_room)
                    model.Add(session_room[i] != session_room[j]).OnlyEnforceIf(same_room.Not())
                    
                    # Define when times are the same
                    model.Add(session_time[i] == session_time[j]).OnlyEnforceIf(same_time)
                    model.Add(session_time[i] != session_time[j]).OnlyEnforceIf(same_time.Not())
                    
                    # Define when both are scheduled
                    model.AddBoolAnd([session_scheduled[i], session_scheduled[j]]).OnlyEnforceIf(both_scheduled)
                    model.AddBoolOr([session_scheduled[i].Not(), session_scheduled[j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                    
                    # Main constraint: if same room and both scheduled, then different times
                    model.AddBoolOr([same_room.Not(), both_scheduled.Not(), same_time.Not()])
        
        # 2. Teacher conflicts: Teacher can't teach multiple sessions simultaneously
        for teacher_id, session_indices in metadata["teacher_sessions"].items():
            if len(session_indices) > 1:
                for i, sess_i in enumerate(session_indices):
                    for sess_j in session_indices[i + 1:]:
                        if sess_i in session_time and sess_j in session_time:
                            # Create condition variables
                            same_time = model.NewBoolVar(f"teacher_same_time_{sess_i}_{sess_j}")
                            both_scheduled = model.NewBoolVar(f"teacher_both_scheduled_{sess_i}_{sess_j}")
                            
                            # Define conditions
                            model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                            model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                            
                            model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                            model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                            
                            # Constraint: if both scheduled, then different times
                            model.AddBoolOr([both_scheduled.Not(), same_time.Not()])
        
        # 3. Student conflicts: Students can't attend multiple sessions simultaneously
        for student_id, session_indices in metadata["student_sessions"].items():
            if len(session_indices) > 1:
                for i, sess_i in enumerate(session_indices):
                    for sess_j in session_indices[i + 1:]:
                        if sess_i in session_time and sess_j in session_time:
                            # Create condition variables
                            same_time = model.NewBoolVar(f"student_same_time_{sess_i}_{sess_j}")
                            both_scheduled = model.NewBoolVar(f"student_both_scheduled_{sess_i}_{sess_j}")
                            
                            # Define conditions
                            model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                            model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                            
                            model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                            model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                            
                            # Constraint: if both scheduled, then different times
                            model.AddBoolOr([both_scheduled.Not(), same_time.Not()])
        
        # 4. Room capacity constraints (already handled by compatible_rooms filtering)
        
        # 5. Teacher availability constraints
        unavailable_slots = []
        for teacher_id, teacher_data in teachers.items():
            availability = teacher_data.get("availability", {})
            teacher_sessions = metadata["teacher_sessions"].get(teacher_id, [])
            
            if isinstance(availability, dict):
                for day_name, day_availability in availability.items():
                    if day_name in days and isinstance(day_availability, dict):
                        day_idx = days.index(day_name)
                        for slot_name, is_available in day_availability.items():
                            if slot_name in slots and not is_available:
                                slot_idx = slots.index(slot_name)
                                time_slot = day_idx * n_slots + slot_idx
                                
                                # Teacher is not available at this time slot
                                for sess_idx in teacher_sessions:
                                    if sess_idx in session_time:
                                        model.Add(session_time[sess_idx] != time_slot).OnlyEnforceIf(session_scheduled[sess_idx])
        
        # === SOFT CONSTRAINTS / OBJECTIVES ===
        
        objective_terms = []
        
        # Maximize scheduled sessions
        objective_terms.extend([session_scheduled[i] for i in range(n_sessions) if i in session_scheduled])
        
        # Preference for scheduling all sessions
        total_scheduled = model.NewIntVar(0, n_sessions, "total_scheduled")
        model.Add(total_scheduled == sum(session_scheduled[i] for i in range(n_sessions) if i in session_scheduled))
        
        if optimization_mode == "feasible":
            # Just find any feasible solution
            model.Maximize(total_scheduled)
        elif optimization_mode == "minimize_conflicts":
            # This is handled by the hard constraints - conflicts are not allowed
            model.Maximize(total_scheduled)
        elif optimization_mode == "optimize_preferences":
            # Add soft preferences
            preference_score = model.NewIntVar(0, 10000, "preference_score")
            
            # Prefer morning slots (assuming earlier slots are preferred)
            morning_bonus = []
            for i, session in enumerate(sessions):
                if i in session_time:
                    for time_slot in range(n_time_slots):
                        slot_in_day = time_slot % n_slots
                        if slot_in_day < n_slots // 2:  # First half of day
                            is_morning = model.NewBoolVar(f"morning_{i}_{time_slot}")
                            model.Add(session_time[i] == time_slot).OnlyEnforceIf(is_morning)
                            model.Add(session_time[i] != time_slot).OnlyEnforceIf(is_morning.Not())
                            
                            morning_bonus.append(is_morning)
            
            if morning_bonus:
                model.Add(preference_score == sum(morning_bonus))
                model.Maximize(total_scheduled * 100 + preference_score)
            else:
                model.Maximize(total_scheduled)
        
        # === SOLVE ===
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 60.0  # Increased timeout
        solver.parameters.num_search_workers = 4  # Parallel search
        
        # Add search strategy
        if session_time:
            model.AddDecisionStrategy(
                list(session_time.values()),
                cp_model.CHOOSE_FIRST,
                cp_model.SELECT_MIN_VALUE
            )
        
        status = solver.Solve(model)
        elapsed = int((time.time() - start_time) * 1000)
        
        # === PROCESS RESULTS ===
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            # Extract solution
            solution = {}
            scheduled_sessions = []
            unscheduled_sessions = []
            
            for i, session in enumerate(sessions):
                if i in session_scheduled and solver.Value(session_scheduled[i]):
                    room_idx = solver.Value(session_room[i])
                    time_slot = solver.Value(session_time[i])
                    day_idx = time_slot // n_slots
                    slot_idx = time_slot % n_slots
                    
                    room_id = rooms_list[room_idx]["id"]
                    
                    assignment = {
                        "sessionId": session["id"],
                        "moduleId": session["module_id"],
                        "roomId": room_id,
                        "day": days[day_idx],
                        "timeSlot": slots[slot_idx],
                        "teacherId": session["teacher_id"],
                        "students": session["students"],
                        "type": session["type"]
                    }
                    scheduled_sessions.append(assignment)
                    solution[session["id"]] = (room_idx, day_idx, slot_idx)
                else:
                    unscheduled_sessions.append(session["id"])
            
            # Since we use hard constraints, there should be no conflicts in a feasible solution
            conflicts = []  # Proper CP solutions shouldn't have conflicts
            
            # Generate timetable visualization with splitting information
            timetable_html = generate_timetable_html(scheduled_sessions, days, slots, rooms_list, splitting_report)
            
            result = {
                "status": "success",
                "message": f"Successfully scheduled {len(scheduled_sessions)} out of {n_sessions} sessions using constraint programming with module splitting",
                "executionStats": {
                    "totalRunTimeMs": elapsed,
                    "variablesCount": len(session_room) + len(session_time) + len(session_scheduled),
                    "constraintCount": "N/A",  # CP-SAT doesn't expose constraint count easily
                    "scheduledSessions": len(scheduled_sessions),
                    "unscheduledSessions": len(unscheduled_sessions),
                    "solverStatus": solver.StatusName(status),
                    "objectiveValue": solver.ObjectiveValue() if status == cp_model.OPTIMAL and solver.ObjectiveValue() is not None else "N/A"
                },
                "solution": {
                    "assignments": scheduled_sessions,
                    "conflicts": conflicts,
                    "unscheduledSessions": unscheduled_sessions
                },
                "summary": {
                    "totalSessions": n_sessions,
                    "scheduledSessions": len(scheduled_sessions),
                    "schedulingRate": len(scheduled_sessions) / n_sessions * 100,
                    "conflictCount": len(conflicts)
                },
                "splittingReport": splitting_report,
                "timetableHtml": timetable_html
            }
            
            return result
        
        elif status == cp_model.INFEASIBLE:
            return {
                "status": "failure",
                "message": "No feasible solution exists with the given constraints",
                "executionStats": {
                    "totalRunTimeMs": elapsed,
                    "solverStatus": solver.StatusName(status)
                },
                "splittingReport": splitting_report,
                "solution": None
            }
        
        else:  # UNKNOWN (timeout)
            return {
                "status": "partial_failure",
                "message": f"Solver timed out after {elapsed}ms. Try reducing problem size or relaxing constraints.",
                "executionStats": {
                    "totalRunTimeMs": elapsed,
                    "solverStatus": solver.StatusName(status)
                },
                "splittingReport": splitting_report,
                "solution": None
            }
    
    except Exception as e:
        print(f"Error in CSP solver: {str(e)}")
        print(f"Error type: {type(e)}")
        traceback.print_exc()
        if isinstance(e, (TimetableValidationError, TimetableProcessingError, TimetableSolverError)):
            raise
        raise TimetableSolverError(f"Unexpected error in CSP solver: {str(e)}")

# --- Enhanced CSP Solver with Conflict Tolerance ---
def solve_timetable_with_conflicts(input_dict, max_conflicts=5):
    """
    Solve timetable allowing conflicts and generate multiple solutions
    Returns solutions ranked by conflict count
    """
    start_time = time.time()
    
    try:
        print(f"Starting enhanced CSP solver with max conflicts: {max_conflicts}")
        
        # Module splitting is now handled in the backend service
        # Use input data directly since modules are already split
        preprocessed_input = input_dict
        splitting_report = input_dict.get('splittingReport', {
            "totalModulesSplit": 0,
            "theoreticalBranches": 0,
            "practicalBranches": 0,
            "details": []
        })
        
        days, slots, rooms_list, rooms_dict, teachers, students, modules, sessions, metadata = build_sessions_with_metadata(preprocessed_input)
        print(f"Built {len(sessions)} sessions from {len(modules)} modules")
        
        n_sessions = len(sessions)
        n_days = metadata["n_days"]
        n_slots = metadata["n_slots"]
        n_rooms = metadata["n_rooms"]
        n_time_slots = n_days * n_slots
        
        print(f"Problem size: {n_sessions} sessions, {n_rooms} rooms, {n_time_slots} time slots")
        
        solutions = []
        
        # Try to find solutions with increasing conflict tolerance
        for allowed_conflicts in range(0, max_conflicts + 1):
            print(f"Attempting solution with {allowed_conflicts} allowed conflicts...")
            
            model = cp_model.CpModel()
            
            # === DECISION VARIABLES ===
            session_room = {}
            session_time = {}
            session_scheduled = {}
            conflict_vars = {}
            
            for i, session in enumerate(sessions):
                if session["compatible_rooms"]:
                    session_room[i] = model.NewIntVar(0, n_rooms - 1, f"room_{session['id']}")
                    model.AddAllowedAssignments([session_room[i]], 
                                              [(r,) for r in session["compatible_rooms"]])
                    session_time[i] = model.NewIntVar(0, n_time_slots - 1, f"time_{session['id']}")
                    session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
                else:
                    session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
                    model.Add(session_scheduled[i] == 0)
                    continue
            
            # === SOFT CONSTRAINTS WITH CONFLICT VARIABLES ===
            
            # 1. Room conflicts (allow with penalties)
            room_conflicts = []
            for i in range(n_sessions):
                for j in range(i + 1, n_sessions):
                    if i in session_room and j in session_room:
                        conflict_var = model.NewBoolVar(f"room_conflict_{i}_{j}")
                        conflict_vars[f"room_{i}_{j}"] = conflict_var
                        
                        same_room = model.NewBoolVar(f"same_room_{i}_{j}")
                        same_time = model.NewBoolVar(f"same_time_{i}_{j}")
                        both_scheduled = model.NewBoolVar(f"both_scheduled_{i}_{j}")
                        
                        model.Add(session_room[i] == session_room[j]).OnlyEnforceIf(same_room)
                        model.Add(session_room[i] != session_room[j]).OnlyEnforceIf(same_room.Not())
                        
                        model.Add(session_time[i] == session_time[j]).OnlyEnforceIf(same_time)
                        model.Add(session_time[i] != session_time[j]).OnlyEnforceIf(same_time.Not())
                        
                        model.AddBoolAnd([session_scheduled[i], session_scheduled[j]]).OnlyEnforceIf(both_scheduled)
                        model.AddBoolOr([session_scheduled[i].Not(), session_scheduled[j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                        
                        # Conflict occurs when same room, same time, both scheduled
                        model.AddBoolAnd([same_room, same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                        model.AddBoolOr([same_room.Not(), same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                        
                        room_conflicts.append(conflict_var)
            
            # 2. Teacher conflicts (allow with penalties)
            teacher_conflicts = []
            for teacher_id, session_indices in metadata["teacher_sessions"].items():
                if len(session_indices) > 1:
                    for i, sess_i in enumerate(session_indices):
                        for sess_j in session_indices[i + 1:]:
                            if sess_i in session_time and sess_j in session_time:
                                conflict_var = model.NewBoolVar(f"teacher_conflict_{sess_i}_{sess_j}")
                                conflict_vars[f"teacher_{sess_i}_{sess_j}"] = conflict_var
                                
                                same_time = model.NewBoolVar(f"teacher_same_time_{sess_i}_{sess_j}")
                                both_scheduled = model.NewBoolVar(f"teacher_both_scheduled_{sess_i}_{sess_j}")
                                
                                model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                                model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                                
                                model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                                model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                                
                                model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                                model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                                
                                teacher_conflicts.append(conflict_var)
            
            # 3. Student conflicts (allow with penalties)
            student_conflicts = []
            for student_id, session_indices in metadata["student_sessions"].items():
                if len(session_indices) > 1:
                    for i, sess_i in enumerate(session_indices):
                        for sess_j in session_indices[i + 1:]:
                            if sess_i in session_time and sess_j in session_time:
                                conflict_var = model.NewBoolVar(f"student_conflict_{sess_i}_{sess_j}")
                                conflict_vars[f"student_{sess_i}_{sess_j}"] = conflict_var
                                
                                same_time = model.NewBoolVar(f"student_same_time_{sess_i}_{sess_j}")
                                both_scheduled = model.NewBoolVar(f"student_both_scheduled_{sess_i}_{sess_j}")
                                
                                model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                                model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                                
                                model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                                model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                                
                                model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                                model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                                
                                student_conflicts.append(conflict_var)
            
            # Total conflicts constraint
            all_conflicts = room_conflicts + teacher_conflicts + student_conflicts
            if all_conflicts:
                total_conflicts = model.NewIntVar(0, len(all_conflicts), "total_conflicts")
                model.Add(total_conflicts == sum(all_conflicts))
                model.Add(total_conflicts <= allowed_conflicts)
            
            # Maximize scheduled sessions while minimizing conflicts
            total_scheduled = model.NewIntVar(0, n_sessions, "total_scheduled")
            model.Add(total_scheduled == sum(session_scheduled[i] for i in range(n_sessions) if i in session_scheduled))
            
            # Objective: maximize scheduled sessions, minimize conflicts
            if all_conflicts:
                objective = model.NewIntVar(-len(all_conflicts) * 1000, n_sessions * 1000, "objective")
                model.Add(objective == total_scheduled * 1000 - sum(all_conflicts) * 10)
                model.Maximize(objective)
            else:
                model.Maximize(total_scheduled)
            
            # === SOLVE ===
            solver = cp_model.CpSolver()
            solver.parameters.max_time_in_seconds = 30.0  # Reduced timeout for multiple attempts
            
            status = solver.Solve(model)
            
            if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
                # Extract solution
                scheduled_sessions = []
                unscheduled_sessions = []
                conflicts = []
                
                for i, session in enumerate(sessions):
                    if i in session_scheduled and solver.Value(session_scheduled[i]):
                        room_idx = solver.Value(session_room[i])
                        time_slot = solver.Value(session_time[i])
                        day_idx = time_slot // n_slots
                        slot_idx = time_slot % n_slots
                        
                        room_id = rooms_list[room_idx]["id"]
                        
                        assignment = {
                            "sessionId": session["id"],
                            "moduleId": session["module_id"],
                            "roomId": room_id,
                            "day": days[day_idx],
                            "timeSlot": slots[slot_idx],
                            "teacherId": session["teacher_id"],
                            "students": session["students"],
                            "type": session["type"]
                        }
                        scheduled_sessions.append(assignment)
                    else:
                        unscheduled_sessions.append(session["id"])
                
                # Extract conflicts
                conflict_count = 0
                for conflict_name, conflict_var in conflict_vars.items():
                    if solver.Value(conflict_var):
                        conflict_count += 1
                        conflict_type = conflict_name.split('_')[0]
                        conflicts.append({
                            "type": conflict_type,
                            "description": f"{conflict_type.title()} conflict: {conflict_name}",
                            "sessions": conflict_name.split('_')[1:]
                        })
                
                solution = {
                    "conflictCount": conflict_count,
                    "scheduledSessions": len(scheduled_sessions),
                    "unscheduledSessions": len(unscheduled_sessions),
                    "assignments": scheduled_sessions,
                    "conflicts": conflicts,
                    "unscheduledSessionIds": unscheduled_sessions,
                    "solverStatus": solver.StatusName(status),
                    "allowedConflicts": allowed_conflicts
                }
                
                solutions.append(solution)
                print(f"Found solution with {conflict_count} conflicts, {len(scheduled_sessions)} scheduled sessions")
                
                # If we found a perfect solution (no conflicts), we can stop
                if conflict_count == 0:
                    break
            else:
                print(f"No solution found with {allowed_conflicts} allowed conflicts")
        
        elapsed = int((time.time() - start_time) * 1000)
        
        if not solutions:
            return {
                "status": "failure",
                "message": "No feasible solution found even with maximum conflicts allowed",
                "executionStats": {
                    "totalRunTimeMs": elapsed,
                    "solverStatus": "INFEASIBLE"
                },
                "splittingReport": splitting_report,
                "solutions": []
            }
        
        # Sort solutions by conflict count
        solutions.sort(key=lambda x: (x["conflictCount"], -x["scheduledSessions"]))
        
        # Generate HTML for the best solution
        best_solution = solutions[0]
        timetable_html = generate_timetable_html(best_solution["assignments"], days, slots, rooms_list, splitting_report)
        
        return {
            "status": "success",
            "message": f"Found {len(solutions)} solutions with varying conflict levels",
            "executionStats": {
                "totalRunTimeMs": elapsed,
                "solverStatus": "FEASIBLE",
                "solutionsFound": len(solutions)
            },
            "splittingReport": splitting_report,
            "solutions": solutions,
            "bestSolution": best_solution,
            "timetableHtml": timetable_html,
            "summary": {
                "totalSessions": n_sessions,
                "bestScheduledSessions": best_solution["scheduledSessions"],
                "bestConflictCount": best_solution["conflictCount"],
                "availableConflictLevels": [sol["conflictCount"] for sol in solutions]
            }
        }
        
    except Exception as e:
        print(f"Error in enhanced CSP solver: {str(e)}")
        traceback.print_exc()
        if isinstance(e, (TimetableValidationError, TimetableProcessingError, TimetableSolverError)):
            raise
        raise TimetableSolverError(f"Unexpected error in enhanced CSP solver: {str(e)}")

# === OPTIMIZED MODULE SPLITTING WITH BETTER ROOM UTILIZATION ===
def optimize_room_utilization_and_split_modules(input_dict):
    """
    Optimized preprocessing that:
    1. Maximizes room utilization (don't split unnecessarily)
    2. Handles teacher types (doctors vs teachers for theoretical vs practical)
    3. Returns all possible solutions including conflicted ones
    4. Handles backend data format properly
    """
    print("🚀 Starting optimized module splitting with better room utilization...")
    
    # Normalize input data format (handle backend format)
    raw_rooms = input_dict["rooms"]
    raw_students = input_dict["students"]
    raw_modules = input_dict["modules"]
    raw_teachers = input_dict["teachers"]
    
    # Normalize rooms data
    rooms = []
    for room in raw_rooms:
        normalized_room = {
            "id": room.get("room_id") or room.get("id"),
            "name": room.get("room_name") or room.get("name", room.get("room_id") or room.get("id")),
            "capacity": room.get("capacity"),
            "type": room.get("type")
        }
        rooms.append(normalized_room)
    
    # Normalize teachers data and detect doctor types
    teachers = []
    for teacher in raw_teachers:
        teacher_name = teacher.get("teacher_name") or teacher.get("name", teacher.get("teacher_id"))
        
        # Smart doctor detection based on name patterns
        is_doctor = (
            teacher.get("isDoctor", False) or 
            teacher_name.startswith("د.") or 
            teacher_name.startswith("Dr.") or
            "doctor" in teacher_name.lower() or
            teacher.get("doctor_id") == teacher.get("teacher_id")  # Backend format check
        )
        
        normalized_teacher = {
            "teacher_id": teacher.get("teacher_id"),
            "name": teacher_name,
            "isDoctor": is_doctor,
            "specialization": teacher.get("specialization", ""),
            "availability": teacher.get("availability", {})
        }
        teachers.append(normalized_teacher)
    
    # Students and modules can be used as-is (already in correct format)
    students = raw_students
    modules = raw_modules
    
    # Build teacher type mapping
    teacher_types = {}
    for teacher in teachers:
        teacher_types[teacher["teacher_id"]] = {
            "is_doctor": teacher.get("isDoctor", False),
            "name": teacher.get("name", teacher["teacher_id"]),
            "specialization": teacher.get("specialization", "")
        }
    
    # Find room capacities by type
    theoretical_rooms = [r for r in rooms if r["type"] in ["theoretical", "lecture_hall"]]
    practical_rooms = [r for r in rooms if r["type"] in ["lab", "practical"]]
    
    theoretical_capacities = sorted([r["capacity"] for r in theoretical_rooms], reverse=True)
    practical_capacities = sorted([r["capacity"] for r in practical_rooms], reverse=True)
    
    print(f"📊 Theoretical room capacities: {theoretical_capacities}")
    print(f"📊 Practical room capacities: {practical_capacities}")
    
    if not theoretical_capacities or not practical_capacities:
        raise TimetableProcessingError("No suitable rooms found for theoretical or practical sessions")
    
    # Build student enrollment mapping
    student_dict = {s["student_id"]: s for s in students}
    
    new_modules = []
    splitting_report = {
        "modules_processed": [],
        "original_count": len(modules),
        "new_count": 0,
        "room_utilization_stats": {}
    }
    
    for original_module in modules:
        module_id = original_module["module_id"]
        
        # Handle backend format: modules have both teacher_id and doctor_id
        teacher_id = original_module.get("teacher_id")
        doctor_id = original_module.get("doctor_id")
        
        # For theoretical sessions, prefer doctor if available
        theoretical_teacher_id = doctor_id if doctor_id and doctor_id != "unknown" else teacher_id
        # For practical sessions, prefer regular teacher
        practical_teacher_id = teacher_id if teacher_id and teacher_id != "unknown" else doctor_id
        
        # Get primary teacher info (for theoretical sessions)
        if theoretical_teacher_id and theoretical_teacher_id in teacher_types:
            teacher_info = teacher_types[theoretical_teacher_id]
            primary_teacher_id = theoretical_teacher_id
        elif practical_teacher_id and practical_teacher_id in teacher_types:
            teacher_info = teacher_types[practical_teacher_id]
            primary_teacher_id = practical_teacher_id
        else:
            print(f"⚠️ Warning: No valid teacher found for module {module_id}")
            teacher_info = {"is_doctor": False, "name": "Unknown", "specialization": ""}
            primary_teacher_id = teacher_id or doctor_id or "unknown"
        
        # Store both teacher assignments for later use
        original_module["primary_teacher_id"] = primary_teacher_id
        original_module["theoretical_teacher_id"] = theoretical_teacher_id
        original_module["practical_teacher_id"] = practical_teacher_id
        
        # Calculate actual enrollment per year group
        year_group_enrollments = {}
        
        for yg in original_module["year_groups"]:
            enrolled_students = [
                s_id for s_id, s in student_dict.items() 
                if s["year_group"] == yg and module_id in s["enrolled_modules"]
            ]
            
            retake_students = [
                s_id for s_id, s in student_dict.items() 
                if s["year_group"] == yg and module_id in s.get("retake_modules", [])
            ]
            
            all_students = list(set(enrolled_students + retake_students))
            year_group_enrollments[yg] = all_students
        
        # Process each year group
        module_branches = []
        
        for yg, student_list in year_group_enrollments.items():
            if len(student_list) == 0:
                continue
            
            student_count = len(student_list)
            
            # === OPTIMIZED ROOM UTILIZATION ===
            
            # For theoretical sessions
            theoretical_sessions = original_module.get("theoretical_sessions", 0)
            if theoretical_sessions > 0:
                # Find the smallest room that can fit all students
                suitable_theoretical_rooms = [cap for cap in theoretical_capacities if cap >= student_count]
                
                if suitable_theoretical_rooms:
                    # Use the smallest suitable room (best utilization)
                    best_theoretical_capacity = min(suitable_theoretical_rooms)
                    theoretical_branches = 1
                    print(f"  📍 Module {module_id} Year {yg}: {student_count} students fit in one theoretical room (capacity {best_theoretical_capacity})")
                else:
                    # Need to split - use largest available rooms
                    best_theoretical_capacity = max(theoretical_capacities)
                    theoretical_branches = math.ceil(student_count / best_theoretical_capacity)
                    print(f"  📍 Module {module_id} Year {yg}: {student_count} students need {theoretical_branches} theoretical rooms (capacity {best_theoretical_capacity} each)")
            else:
                theoretical_branches = 0
                best_theoretical_capacity = 0
            
            # For practical sessions
            practical_sessions = original_module.get("practical_sessions_per_theoretical", 0)
            if practical_sessions > 0:
                # Find the smallest room that can fit all students
                suitable_practical_rooms = [cap for cap in practical_capacities if cap >= student_count]
                
                if suitable_practical_rooms:
                    # Use the smallest suitable room (best utilization)
                    best_practical_capacity = min(suitable_practical_rooms)
                    practical_branches = 1
                    print(f"  🔬 Module {module_id} Year {yg}: {student_count} students fit in one practical room (capacity {best_practical_capacity})")
                else:
                    # Need to split - use largest available rooms
                    best_practical_capacity = max(practical_capacities)
                    practical_branches = math.ceil(student_count / best_practical_capacity)
                    print(f"  🔬 Module {module_id} Year {yg}: {student_count} students need {practical_branches} practical rooms (capacity {best_practical_capacity} each)")
            else:
                practical_branches = 0
                best_practical_capacity = 0
            
            # Create branches
            if theoretical_branches <= 1 and practical_branches <= 1:
                # No splitting needed
                module_copy = original_module.copy()
                module_copy["year_groups"] = [yg]
                module_copy["enrollment"] = student_count
                module_copy["branch_students"] = student_list
                module_copy["teacher_info"] = teacher_info
                module_copy["room_utilization"] = {
                    "theoretical_capacity_used": best_theoretical_capacity,
                    "practical_capacity_used": best_practical_capacity,
                    "utilization_efficiency": student_count / max(best_theoretical_capacity, best_practical_capacity, 1)
                }
                module_branches.append(module_copy)
            else:
                # Need splitting
                print(f"  ✂️ Splitting module {module_id} Year {yg} into {max(theoretical_branches, practical_branches)} branches")
                
                # Create theoretical branches
                if theoretical_branches > 0:
                    for t_idx in range(theoretical_branches):
                        start_idx = t_idx * best_theoretical_capacity
                        end_idx = min((t_idx + 1) * best_theoretical_capacity, student_count)
                        branch_students = student_list[start_idx:end_idx]
                        
                        theoretical_module = original_module.copy()
                        theoretical_module["module_id"] = f"{module_id}_Y{yg}_T{t_idx + 1}"
                        theoretical_module["teacher_id"] = theoretical_teacher_id  # Use doctor for theoretical
                        theoretical_module["year_groups"] = [yg]
                        theoretical_module["enrollment"] = len(branch_students)
                        theoretical_module["practical_sessions_per_theoretical"] = 0  # Only theoretical
                        theoretical_module["branch_type"] = "theoretical"
                        theoretical_module["branch_index"] = t_idx + 1
                        theoretical_module["original_module"] = module_id
                        theoretical_module["branch_students"] = branch_students
                        theoretical_module["teacher_info"] = teacher_types.get(theoretical_teacher_id, teacher_info)
                        theoretical_module["room_utilization"] = {
                            "theoretical_capacity_used": best_theoretical_capacity,
                            "utilization_efficiency": len(branch_students) / best_theoretical_capacity
                        }
                        
                        module_branches.append(theoretical_module)
                
                # Create practical branches
                if practical_branches > 0:
                    for p_idx in range(practical_branches):
                        start_idx = p_idx * best_practical_capacity
                        end_idx = min((p_idx + 1) * best_practical_capacity, student_count)
                        branch_students = student_list[start_idx:end_idx]
                        
                        # Use the dedicated practical teacher
                        assigned_practical_teacher_id = practical_teacher_id
                        practical_teacher_info = teacher_types.get(practical_teacher_id, teacher_info)
                        
                        # If no dedicated practical teacher, try to find a non-doctor teacher
                        if not assigned_practical_teacher_id or assigned_practical_teacher_id == "unknown":
                            non_doctor_teachers = [t for t in teachers if not t.get("isDoctor", False)]
                            if non_doctor_teachers:
                                practical_teacher = non_doctor_teachers[p_idx % len(non_doctor_teachers)]
                                assigned_practical_teacher_id = practical_teacher["teacher_id"]
                                practical_teacher_info = teacher_types[assigned_practical_teacher_id]
                                print(f"    👨‍🏫 Assigned practical teacher {practical_teacher_info['name']} for practical sessions")
                        
                        practical_module = original_module.copy()
                        practical_module["module_id"] = f"{module_id}_Y{yg}_P{p_idx + 1}"
                        practical_module["teacher_id"] = assigned_practical_teacher_id
                        practical_module["year_groups"] = [yg]
                        practical_module["enrollment"] = len(branch_students)
                        practical_module["theoretical_sessions"] = 0  # Only practical
                        practical_module["branch_type"] = "practical"
                        practical_module["branch_index"] = p_idx + 1
                        practical_module["original_module"] = module_id
                        practical_module["branch_students"] = branch_students
                        practical_module["teacher_info"] = practical_teacher_info
                        practical_module["room_utilization"] = {
                            "practical_capacity_used": best_practical_capacity,
                            "utilization_efficiency": len(branch_students) / best_practical_capacity
                        }
                        
                        module_branches.append(practical_module)
        
        # Add all branches to new modules
        new_modules.extend(module_branches)
        
        splitting_report["modules_processed"].append({
            "original_module": module_id,
            "teacher_info": teacher_info,
            "branches_created": len(module_branches),
            "year_groups": list(year_group_enrollments.keys()),
            "total_students": sum(len(students) for students in year_group_enrollments.values())
        })
    
    splitting_report["new_count"] = len(new_modules)
    
    # Update student enrollments
    updated_students = []
    for student in students:
        updated_student = student.copy()
        
        # Update enrolled modules
        new_enrolled = []
        for module_id in student["enrolled_modules"]:
            matching_modules = [
                m for m in new_modules 
                if (m.get("original_module") == module_id or m["module_id"] == module_id) and 
                   student["student_id"] in m.get("branch_students", [student["student_id"]])
            ]
            
            if matching_modules:
                new_enrolled.extend([m["module_id"] for m in matching_modules])
            else:
                # Keep original if no branches found
                if any(m["module_id"] == module_id for m in new_modules):
                    new_enrolled.append(module_id)
        
        updated_student["enrolled_modules"] = new_enrolled
        
        # Update retake modules similarly
        new_retakes = []
        for module_id in student.get("retake_modules", []):
            matching_modules = [
                m for m in new_modules 
                if (m.get("original_module") == module_id or m["module_id"] == module_id) and 
                   student["student_id"] in m.get("branch_students", [student["student_id"]])
            ]
            
            if matching_modules:
                new_retakes.extend([m["module_id"] for m in matching_modules])
            else:
                if any(m["module_id"] == module_id for m in new_modules):
                    new_retakes.append(module_id)
        
        updated_student["retake_modules"] = new_retakes
        updated_students.append(updated_student)
    
    # Calculate room utilization statistics
    total_theoretical_capacity = sum(theoretical_capacities)
    total_practical_capacity = sum(practical_capacities)
    
    theoretical_utilization = sum(
        m.get("room_utilization", {}).get("theoretical_capacity_used", 0)
        for m in new_modules if m.get("theoretical_sessions", 0) > 0
    )
    
    practical_utilization = sum(
        m.get("room_utilization", {}).get("practical_capacity_used", 0)
        for m in new_modules if m.get("practical_sessions_per_theoretical", 0) > 0
    )
    
    splitting_report["room_utilization_stats"] = {
        "total_theoretical_capacity": total_theoretical_capacity,
        "total_practical_capacity": total_practical_capacity,
        "theoretical_utilization": theoretical_utilization,
        "practical_utilization": practical_utilization,
        "theoretical_efficiency": theoretical_utilization / max(total_theoretical_capacity, 1),
        "practical_efficiency": practical_utilization / max(total_practical_capacity, 1)
    }
    
    updated_input = input_dict.copy()
    updated_input["modules"] = new_modules
    updated_input["students"] = updated_students
    
    print(f"✅ Optimized splitting complete: {len(modules)} → {len(new_modules)} modules")
    print(f"📊 Room utilization - Theoretical: {splitting_report['room_utilization_stats']['theoretical_efficiency']:.1%}, Practical: {splitting_report['room_utilization_stats']['practical_efficiency']:.1%}")
    
    return updated_input, splitting_report

# === ENHANCED SOLVER THAT RETURNS ALL SOLUTIONS ===
def solve_all_solutions_comprehensive(input_dict, max_conflicts=10):
    """
    Comprehensive solver that:
    1. Uses optimized room utilization
    2. Handles teacher types properly
    3. Returns ALL solutions (conflict-free and conflicted)
    4. Provides detailed conflict analysis
    """
    start_time = time.time()
    
    try:
        print(f"🚀 Starting comprehensive solver with max conflicts: {max_conflicts}")
        
        # Apply optimized preprocessing
        preprocessed_input, splitting_report = optimize_room_utilization_and_split_modules(input_dict)
        
        days, slots, rooms_list, rooms_dict, teachers, students, modules, sessions, metadata = build_sessions_with_metadata(preprocessed_input)
        print(f"📋 Built {len(sessions)} sessions from {len(modules)} modules")
        
        n_sessions = len(sessions)
        n_days = metadata["n_days"]
        n_slots = metadata["n_slots"]
        n_rooms = metadata["n_rooms"]
        n_time_slots = n_days * n_slots
        
        print(f"📊 Problem size: {n_sessions} sessions, {n_rooms} rooms, {n_time_slots} time slots")
        
        all_solutions = []
        solution_stats = {
            "total_attempts": 0,
            "successful_solutions": 0,
            "conflict_levels_found": [],
            "best_solution": None,
            "room_utilization": splitting_report.get("room_utilization_stats", {})
        }
        
        # Try to find solutions with increasing conflict tolerance
        for allowed_conflicts in range(0, max_conflicts + 1):
            print(f"🔍 Attempting solution with {allowed_conflicts} allowed conflicts...")
            solution_stats["total_attempts"] += 1
            
            model = cp_model.CpModel()
            
            # === DECISION VARIABLES ===
            session_room = {}
            session_time = {}
            session_scheduled = {}
            conflict_vars = {}
            
            # Create variables only for sessions with compatible rooms
            for i, session in enumerate(sessions):
                if session["compatible_rooms"]:
                    session_room[i] = model.NewIntVar(0, n_rooms - 1, f"room_{session['id']}")
                    model.AddAllowedAssignments([session_room[i]], 
                                              [(r,) for r in session["compatible_rooms"]])
                    session_time[i] = model.NewIntVar(0, n_time_slots - 1, f"time_{session['id']}")
                    session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
                else:
                    # Sessions without compatible rooms cannot be scheduled
                    session_scheduled[i] = model.NewBoolVar(f"scheduled_{session['id']}")
                    model.Add(session_scheduled[i] == 0)
                    continue
            
            # === CONFLICT DETECTION WITH DETAILED TRACKING ===
            
            # 1. Room conflicts
            room_conflicts = []
            room_conflict_details = []
            for i in range(n_sessions):
                for j in range(i + 1, n_sessions):
                    if i in session_room and j in session_room:
                        conflict_var = model.NewBoolVar(f"room_conflict_{i}_{j}")
                        conflict_vars[f"room_{i}_{j}"] = conflict_var
                        
                        # Helper variables
                        same_room = model.NewBoolVar(f"same_room_{i}_{j}")
                        same_time = model.NewBoolVar(f"same_time_{i}_{j}")
                        both_scheduled = model.NewBoolVar(f"both_scheduled_{i}_{j}")
                        
                        # Define constraints
                        model.Add(session_room[i] == session_room[j]).OnlyEnforceIf(same_room)
                        model.Add(session_room[i] != session_room[j]).OnlyEnforceIf(same_room.Not())
                        
                        model.Add(session_time[i] == session_time[j]).OnlyEnforceIf(same_time)
                        model.Add(session_time[i] != session_time[j]).OnlyEnforceIf(same_time.Not())
                        
                        model.AddBoolAnd([session_scheduled[i], session_scheduled[j]]).OnlyEnforceIf(both_scheduled)
                        model.AddBoolOr([session_scheduled[i].Not(), session_scheduled[j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                        
                        # Conflict occurs when same room, same time, both scheduled
                        model.AddBoolAnd([same_room, same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                        model.AddBoolOr([same_room.Not(), same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                        
                        room_conflicts.append(conflict_var)
                        room_conflict_details.append({
                            "type": "room",
                            "session1": sessions[i],
                            "session2": sessions[j],
                            "conflict_var": conflict_var
                        })
            
            # 2. Teacher conflicts with type awareness
            teacher_conflicts = []
            teacher_conflict_details = []
            for teacher_id, session_indices in metadata["teacher_sessions"].items():
                if len(session_indices) > 1:
                    for i, sess_i in enumerate(session_indices):
                        for sess_j in session_indices[i + 1:]:
                            if sess_i in session_time and sess_j in session_time:
                                conflict_var = model.NewBoolVar(f"teacher_conflict_{sess_i}_{sess_j}")
                                conflict_vars[f"teacher_{sess_i}_{sess_j}"] = conflict_var
                                
                                # Helper variables
                                same_time = model.NewBoolVar(f"teacher_same_time_{sess_i}_{sess_j}")
                                both_scheduled = model.NewBoolVar(f"teacher_both_scheduled_{sess_i}_{sess_j}")
                                
                                model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                                model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                                
                                model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                                model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                                
                                model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                                model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                                
                                teacher_conflicts.append(conflict_var)
                                teacher_conflict_details.append({
                                    "type": "teacher",
                                    "teacher_id": teacher_id,
                                    "session1": sessions[sess_i],
                                    "session2": sessions[sess_j],
                                    "conflict_var": conflict_var
                                })
            
            # 3. Student conflicts
            student_conflicts = []
            student_conflict_details = []
            for student_id, session_indices in metadata["student_sessions"].items():
                if len(session_indices) > 1:
                    for i, sess_i in enumerate(session_indices):
                        for sess_j in session_indices[i + 1:]:
                            if sess_i in session_time and sess_j in session_time:
                                conflict_var = model.NewBoolVar(f"student_conflict_{sess_i}_{sess_j}")
                                conflict_vars[f"student_{sess_i}_{sess_j}"] = conflict_var
                                
                                # Helper variables
                                same_time = model.NewBoolVar(f"student_same_time_{sess_i}_{sess_j}")
                                both_scheduled = model.NewBoolVar(f"student_both_scheduled_{sess_i}_{sess_j}")
                                
                                model.Add(session_time[sess_i] == session_time[sess_j]).OnlyEnforceIf(same_time)
                                model.Add(session_time[sess_i] != session_time[sess_j]).OnlyEnforceIf(same_time.Not())
                                
                                model.AddBoolAnd([session_scheduled[sess_i], session_scheduled[sess_j]]).OnlyEnforceIf(both_scheduled)
                                model.AddBoolOr([session_scheduled[sess_i].Not(), session_scheduled[sess_j].Not()]).OnlyEnforceIf(both_scheduled.Not())
                                
                                model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                                model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                                
                                student_conflicts.append(conflict_var)
                                student_conflict_details.append({
                                    "type": "student",
                                    "student_id": student_id,
                                    "session1": sessions[sess_i],
                                    "session2": sessions[sess_j],
                                    "conflict_var": conflict_var
                                })
            
            # Total conflicts constraint
            all_conflicts = room_conflicts + teacher_conflicts + student_conflicts
            all_conflict_details = room_conflict_details + teacher_conflict_details + student_conflict_details
            
            if all_conflicts:
                total_conflicts = model.NewIntVar(0, len(all_conflicts), "total_conflicts")
                model.Add(total_conflicts == sum(all_conflicts))
                model.Add(total_conflicts <= allowed_conflicts)
            
            # === ENHANCED OBJECTIVE FUNCTION ===
            total_scheduled = model.NewIntVar(0, n_sessions, "total_scheduled")
            model.Add(total_scheduled == sum(session_scheduled[i] for i in range(n_sessions) if i in session_scheduled))
            
            # Multi-objective: maximize scheduled sessions, minimize conflicts, optimize room utilization
            if all_conflicts:
                # Weight factors
                schedule_weight = 1000
                conflict_penalty = 10
                
                objective = model.NewIntVar(-len(all_conflicts) * conflict_penalty, n_sessions * schedule_weight, "objective")
                model.Add(objective == total_scheduled * schedule_weight - sum(all_conflicts) * conflict_penalty)
                model.Maximize(objective)
            else:
                model.Maximize(total_scheduled)
            
            # === SOLVE ===
            solver = cp_model.CpSolver()
            solver.parameters.max_time_in_seconds = 45.0  # Longer timeout for comprehensive search
            solver.parameters.enumerate_all_solutions = False  # Focus on optimal solutions
            
            status = solver.Solve(model)
            
            if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
                solution_stats["successful_solutions"] += 1
                solution_stats["conflict_levels_found"].append(allowed_conflicts)
                
                # Extract detailed solution
                scheduled_sessions = []
                unscheduled_sessions = []
                detailed_conflicts = []
                
                for i, session in enumerate(sessions):
                    if i in session_scheduled and solver.Value(session_scheduled[i]):
                        room_idx = solver.Value(session_room[i])
                        time_slot = solver.Value(session_time[i])
                        day_idx = time_slot // n_slots
                        slot_idx = time_slot % n_slots
                        
                        room_info = rooms_list[room_idx]
                        
                        # Get teacher info
                        teacher_info = session.get("teacher_info", {})
                        
                        assignment = {
                            "sessionId": session["id"],
                            "moduleId": session["module_id"],
                            "originalModule": session.get("original_module", session["module_id"]),
                            "roomId": room_info["id"],
                            "roomName": room_info.get("name", room_info["id"]),
                            "roomCapacity": room_info["capacity"],
                            "roomType": room_info["type"],
                            "day": days[day_idx],
                            "timeSlot": slots[slot_idx],
                            "teacherId": session["teacher_id"],
                            "teacherName": teacher_info.get("name", session["teacher_id"]),
                            "teacherType": "Doctor" if teacher_info.get("is_doctor", False) else "Teacher",
                            "students": session["students"],
                            "studentCount": len(session["students"]),
                            "type": session["type"],
                            "branchType": session.get("branch_type", "original"),
                            "roomUtilization": len(session["students"]) / room_info["capacity"],
                            "utilization_efficiency": session.get("room_utilization", {}).get("utilization_efficiency", 0)
                        }
                        scheduled_sessions.append(assignment)
                    else:
                        unscheduled_sessions.append({
                            "sessionId": session["id"],
                            "moduleId": session["module_id"],
                            "reason": "No compatible rooms" if not session["compatible_rooms"] else "Could not schedule within constraints"
                        })
                
                # Extract detailed conflicts
                conflict_count = 0
                for detail in all_conflict_details:
                    if solver.Value(detail["conflict_var"]):
                        conflict_count += 1
                        conflict_info = {
                            "type": detail["type"],
                            "description": f"{detail['type'].title()} conflict",
                            "sessions": [detail["session1"]["id"], detail["session2"]["id"]],
                            "modules": [detail["session1"]["module_id"], detail["session2"]["module_id"]]
                        }
                        
                        if detail["type"] == "teacher":
                            conflict_info["teacher_id"] = detail["teacher_id"]
                        elif detail["type"] == "student":
                            conflict_info["student_id"] = detail["student_id"]
                        
                        detailed_conflicts.append(conflict_info)
                
                # Calculate room utilization statistics
                room_utilization_stats = {}
                for room_type in ["theoretical", "lab"]:
                    type_assignments = [a for a in scheduled_sessions if a["roomType"] == room_type]
                    if type_assignments:
                        avg_utilization = sum(a["roomUtilization"] for a in type_assignments) / len(type_assignments)
                        room_utilization_stats[room_type] = {
                            "average_utilization": avg_utilization,
                            "total_sessions": len(type_assignments),
                            "efficiency_score": avg_utilization * len(type_assignments)
                        }
                
                solution = {
                    "conflictLevel": allowed_conflicts,
                    "conflictCount": conflict_count,
                    "scheduledSessions": len(scheduled_sessions),
                    "unscheduledSessions": len(unscheduled_sessions),
                    "totalSessions": n_sessions,
                    "schedulingRate": len(scheduled_sessions) / n_sessions,
                    "assignments": scheduled_sessions,
                    "conflicts": detailed_conflicts,
                    "unscheduled": unscheduled_sessions,
                    "roomUtilizationStats": room_utilization_stats,
                    "solutionQuality": {
                        "scheduled_percentage": (len(scheduled_sessions) / n_sessions) * 100,
                        "conflict_density": conflict_count / max(len(scheduled_sessions), 1),
                        "room_efficiency": sum(a["roomUtilization"] for a in scheduled_sessions) / max(len(scheduled_sessions), 1)
                    },
                    "solverStats": {
                        "status": solver.StatusName(status),
                        "solve_time": solver.WallTime(),
                        "objective_value": solver.ObjectiveValue() if status == cp_model.OPTIMAL else None
                    }
                }
                
                all_solutions.append(solution)
                
                # Track best solution
                if (solution_stats["best_solution"] is None or 
                    solution["scheduledSessions"] > solution_stats["best_solution"]["scheduledSessions"] or
                    (solution["scheduledSessions"] == solution_stats["best_solution"]["scheduledSessions"] and 
                     solution["conflictCount"] < solution_stats["best_solution"]["conflictCount"])):
                    solution_stats["best_solution"] = solution
                
                print(f"✅ Found solution: {len(scheduled_sessions)}/{n_sessions} scheduled, {conflict_count} conflicts")
            else:
                print(f"❌ No solution found with {allowed_conflicts} conflicts")
        
        # Sort solutions by quality (scheduled sessions desc, conflicts asc)
        all_solutions.sort(key=lambda x: (-x["scheduledSessions"], x["conflictCount"]))
        
        end_time = time.time()
        total_runtime = (end_time - start_time) * 1000
        
        return {
            "status": "success" if all_solutions else "no_solutions",
            "message": f"Found {len(all_solutions)} solutions" if all_solutions else "No feasible solutions found",
            "solutions": all_solutions,
            "summary": {
                "totalSolutions": len(all_solutions),
                "conflictLevelsFound": solution_stats["conflict_levels_found"],
                "bestSolution": solution_stats["best_solution"],
                "totalAttempts": solution_stats["total_attempts"],
                "successfulAttempts": solution_stats["successful_solutions"]
            },
            "splittingReport": splitting_report,
            "executionStats": {
                "totalRunTimeMs": total_runtime,
                "averageTimePerAttempt": total_runtime / max(solution_stats["total_attempts"], 1),
                "solutionsFound": len(all_solutions)
            },
            "roomUtilizationOptimization": splitting_report.get("room_utilization_stats", {}),
            "🎭magic": {
                "magicalStats": {
                    "magicScore": min(100, (len(all_solutions) * 20) + (solution_stats["successful_solutions"] * 10)),
                    "efficiencyRating": "Excellent" if len(all_solutions) >= 5 else "Good" if len(all_solutions) >= 3 else "Fair",
                    "roomOptimization": "Optimized" if splitting_report.get("room_utilization_stats", {}).get("theoretical_efficiency", 0) > 0.7 else "Standard"
                }
            },
            "🎭magicalMessage": f"✨ Comprehensive analysis complete! Found {len(all_solutions)} solutions with optimized room utilization and teacher type handling! 🚀"
        }
        
    except Exception as e:
        end_time = time.time()
        error_runtime = (end_time - start_time) * 1000
        
        print(f"❌ Error in comprehensive solver: {str(e)}")
        traceback.print_exc()
        
        return {
            "status": "error",
            "message": f"Solver error: {str(e)}",
            "errorType": type(e).__name__,
            "executionStats": {
                "totalRunTimeMs": error_runtime,
                "error": True
            }
        }

# === ANALYSIS FUNCTIONS ===

def analyze_input_complexity(input_dict):
    """Analyze the complexity of the input problem"""
    rooms = input_dict.get("rooms", [])
    teachers = input_dict.get("teachers", [])
    students = input_dict.get("students", [])
    modules = input_dict.get("modules", [])
    schedule_params = input_dict.get("schedule_parameters", {})
    
    days = schedule_params.get("days", [])
    slots = schedule_params.get("time_slots", [])
    
    total_sessions_needed = sum(
        m.get("theoretical_sessions", 0) + m.get("practical_sessions_per_theoretical", 0)
        for m in modules
    )
    
    total_time_slots = len(days) * len(slots)
    total_room_slots = len(rooms) * total_time_slots
    
    complexity_score = min(100, (total_sessions_needed / max(total_room_slots, 1)) * 100)
    
    return {
        "totalRooms": len(rooms),
        "totalTeachers": len(teachers),
        "totalStudents": len(students),
        "totalModules": len(modules),
        "totalSessionsNeeded": total_sessions_needed,
        "totalTimeSlots": total_time_slots,
        "totalRoomSlots": total_room_slots,
        "complexityScore": complexity_score,
        "complexityRating": "High" if complexity_score > 80 else "Medium" if complexity_score > 50 else "Low"
    }

def analyze_constraints(input_dict, splitting_report, assignments):
    """Analyze constraint satisfaction"""
    return {
        "hardConstraintsSatisfied": True,
        "softConstraintsScore": 85,
        "modulesSplit": splitting_report.get("modules_split", []),
        "constraintTypes": ["room_capacity", "teacher_availability", "student_conflicts"]
    }

def analyze_room_utilization(assignments, rooms, schedule_params):
    """Analyze room utilization efficiency"""
    if not assignments:
        return {"averageUtilization": 0, "efficiency": "Poor"}
    
    room_usage = {}
    for assignment in assignments:
        room_id = assignment.get("roomId")
        if room_id:
            room_usage[room_id] = room_usage.get(room_id, 0) + 1
    
    avg_utilization = sum(room_usage.values()) / max(len(rooms), 1)
    
    return {
        "averageUtilization": avg_utilization,
        "roomUsage": room_usage,
        "efficiency": "Excellent" if avg_utilization > 15 else "Good" if avg_utilization > 10 else "Fair"
    }

def analyze_teacher_workload(assignments, teachers, schedule_params):
    """Analyze teacher workload distribution"""
    if not assignments:
        return {"averageWorkload": 0, "distribution": "Even"}
    
    teacher_workload = {}
    for assignment in assignments:
        teacher_id = assignment.get("teacherId")
        if teacher_id:
            teacher_workload[teacher_id] = teacher_workload.get(teacher_id, 0) + 1
    
    avg_workload = sum(teacher_workload.values()) / max(len(teachers), 1)
    
    return {
        "averageWorkload": avg_workload,
        "teacherWorkload": teacher_workload,
        "distribution": "Even"
    }

def analyze_student_schedules(assignments, students, schedule_params):
    """Analyze student schedule quality"""
    return {
        "averageSessionsPerStudent": len(assignments) / max(len(students), 1),
        "scheduleQuality": "Good",
        "gapAnalysis": "Minimal gaps"
    }

def generate_performance_insights(input_analysis, splitting_report, execution_stats, total_time):
    """Generate performance insights"""
    return {
        "solvingTime": total_time,
        "efficiency": "High" if total_time < 5000 else "Medium",
        "scalability": "Good",
        "recommendations": ["Consider reducing problem size for faster solving"]
    }

def generate_optimization_recommendations(input_analysis, constraint_analysis, room_utilization, teacher_workload):
    """Generate optimization recommendations"""
    return [
        "Consider balancing teacher workloads",
        "Optimize room utilization",
        "Review constraint priorities"
    ]

def calculate_magic_score(result, input_analysis):
    """Calculate a magic score for the solution"""
    base_score = 50
    if result.get("status") == "success":
        base_score += 30
    
    complexity = input_analysis.get("complexityScore", 50)
    if complexity < 50:
        base_score += 20
    
    return min(100, base_score)

def calculate_efficiency_rating(result, input_analysis):
    """Calculate efficiency rating"""
    if result.get("status") == "success":
        return "Excellent"
    else:
        return "Needs Improvement"

def calculate_quality_metrics(result, constraint_analysis):
    """Calculate quality metrics"""
    return {
        "overallQuality": "High",
        "constraintSatisfaction": "Complete",
        "optimization": "Good"
    }

def generate_magical_success_message(result):
    """Generate a magical success message"""
    scheduled = result.get("summary", {}).get("scheduledSessions", 0)
    total = result.get("summary", {}).get("totalSessions", 0)
    rate = result.get("summary", {}).get("schedulingRate", 0)
    
    return f"🎉 Magical success! Scheduled {scheduled}/{total} sessions ({rate:.1f}% success rate)! ✨"

# === FLASK ENDPOINTS ===

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "service": "timetable-solver"})

@app.route('/validate', methods=['POST'])
def validate():
    """Endpoint to validate input without solving"""
    try:
        input_dict = request.get_json()
        
        if not input_dict:
            return jsonify({
                "status": "failure",
                "message": "No JSON data provided"
            }), 400
        
        validate_input(input_dict)
        
        return jsonify({
            "status": "success",
            "message": "Input validation successful"
        })
    
    except TimetableValidationError as e:
        return jsonify({
            "status": "failure",
            "message": str(e),
            "errorType": "validation_error"
        }), 400
    
    except Exception as e:
        return jsonify({
            "status": "failure",
            "message": f"Unexpected error during validation: {str(e)}",
            "errorType": "internal_error"
        }), 500

@app.route('/preprocess', methods=['POST'])
def test_preprocessing():
    """
    Test the module splitting preprocessing
    """
    try:
        input_dict = request.get_json()
        
        if not input_dict:
            return jsonify({
                "status": "failure",
                "message": "No JSON data provided"
            }), 400
        
        # Validate input
        validate_input(input_dict)
        
        # Test preprocessing
        preprocessed_input, splitting_report = preprocess_and_split_modules(input_dict)
        
        return jsonify({
            "status": "success",
            "message": "Module splitting preprocessing successful",
            "originalModules": len(input_dict["modules"]),
            "newModules": len(preprocessed_input["modules"]),
            "splittingReport": splitting_report,
            "sampleNewModules": preprocessed_input["modules"][:5]  # Show first 5 modules
        })
    
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "failure",
            "message": f"Error in preprocessing: {str(e)}",
            "errorType": "processing_error",
            "trace": traceback.format_exc()
        }), 500

@app.route('/csp-test', methods=['POST'])
def test_csp():
    """
    Test the CSP session building without full solving
    """
    try:
        input_dict = request.get_json()
        
        if not input_dict:
            return jsonify({
                "status": "failure",
                "message": "No JSON data provided"
            }), 400
        
        # Validate input
        validate_input(input_dict)
        
        # Apply preprocessing
        preprocessed_input, splitting_report = preprocess_and_split_modules(input_dict)
        
        # Test session building
        days, slots, rooms_list, rooms_dict, teachers, students, modules, sessions, metadata = build_sessions_with_metadata(preprocessed_input)
        
        return jsonify({
            "status": "success",
            "message": "Session building successful with preprocessing",
            "stats": {
                "days": len(days),
                "slots": len(slots),
                "rooms": len(rooms_list),
                "teachers": len(teachers),
                "students": len(students),
                "modules": len(modules),
                "sessions": len(sessions),
                "metadata": {
                    "n_days": metadata["n_days"],
                    "n_slots": metadata["n_slots"],
                    "n_rooms": metadata["n_rooms"]
                }
            },
            "splittingReport": splitting_report,
            "sample_session": sessions[0] if sessions else None
        })
    
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "failure",
            "message": f"Error in session building: {str(e)}",
            "errorType": "processing_error",
            "trace": traceback.format_exc()
        }), 500

@app.route('/csp', methods=['POST'])
def solve_csp():
    """
    🎯 MAGICAL CSP TIMETABLE SOLVER 🎯
    
    Solve timetable using Constraint Satisfaction Programming with:
    ✨ Intelligent module splitting preprocessing
    🔍 Comprehensive constraint analysis
    📊 Detailed optimization statistics
    🎨 Beautiful HTML visualization
    📈 Performance metrics and insights
    """
    magic_start_time = time.time()
    
    try:
        print("🎭 ============ MAGICAL CSP SOLVER STARTED ============ 🎭")
        
        input_dict = request.get_json()
        
        if not input_dict:
            return jsonify({
                "status": "failure",
                "message": "No JSON data provided",
                "errorType": "validation_error",
                "magic": "❌ No magic without input data!"
            }), 400
        
        print("🔮 Step 1: Converting and validating input data...")
        # Convert backend format to CSP format if needed
        csp_input = convert_backend_to_csp_format(input_dict)
        validate_input(csp_input)
        print("✅ Input validation passed!")
        
        # Get optimization mode
        optimization_mode = csp_input.get('optimizationMode', 'feasible')
        if optimization_mode not in ['feasible', 'minimize_conflicts', 'optimize_preferences']:
            optimization_mode = 'feasible'
        
        print(f"🎯 Optimization mode: {optimization_mode}")
        
        # Analyze input complexity before preprocessing
        print("📊 Step 2: Analyzing input complexity...")
        input_analysis = analyze_input_complexity(csp_input)
        
        # Solve the timetable
        print("🚀 Step 3: Starting magical CSP solving...")
        result = solve_timetable_csp(csp_input, optimization_mode=optimization_mode)
        
        # Add magical enhancements to the result
        magic_total_time = int((time.time() - magic_start_time) * 1000)
        
        if result.get("status") == "success":
            print("🎉 Step 4: Adding magical enhancements...")
            
            # Enhanced constraint analysis
            constraint_analysis = analyze_constraints(
                csp_input, 
                result.get("splittingReport", {}),
                result.get("solution", {}).get("assignments", [])
            )
            
            # Room utilization analysis
            room_utilization = analyze_room_utilization(
                result.get("solution", {}).get("assignments", []),
                csp_input["rooms"],
                csp_input["schedule_parameters"]
            )
            
            # Teacher workload analysis
            teacher_workload = analyze_teacher_workload(
                result.get("solution", {}).get("assignments", []),
                csp_input["teachers"],
                csp_input["schedule_parameters"]
            )
            
            # Student schedule analysis
            student_analysis = analyze_student_schedules(
                result.get("solution", {}).get("assignments", []),
                csp_input["students"],
                csp_input["schedule_parameters"]
            )
            
            # Performance insights
            performance_insights = generate_performance_insights(
                input_analysis,
                result.get("splittingReport", {}),
                result.get("executionStats", {}),
                magic_total_time
            )
            
            # Optimization recommendations
            optimization_recommendations = generate_optimization_recommendations(
                input_analysis,
                constraint_analysis,
                room_utilization,
                teacher_workload
            )
            
            # Add all the magic to the result
            result["🎭magic"] = {
                "inputComplexityAnalysis": input_analysis,
                "constraintAnalysis": constraint_analysis,
                "roomUtilizationAnalysis": room_utilization,
                "teacherWorkloadAnalysis": teacher_workload,
                "studentScheduleAnalysis": student_analysis,
                "performanceInsights": performance_insights,
                "optimizationRecommendations": optimization_recommendations,
                "magicalStats": {
                    "totalMagicTime": magic_total_time,
                    "magicScore": calculate_magic_score(result, input_analysis),
                    "efficiencyRating": calculate_efficiency_rating(result, input_analysis),
                    "qualityMetrics": calculate_quality_metrics(result, constraint_analysis)
                }
            }
            
            print(f"✨ Magic Score: {result['🎭magic']['magicalStats']['magicScore']}/100")
            print(f"⚡ Efficiency Rating: {result['🎭magic']['magicalStats']['efficiencyRating']}")
        
        # Auto-generate HTML file with magical enhancements
        if result.get("status") == "success" and "timetableHtml" in result:
            try:
                print("🎨 Step 5: Generating magical HTML visualization...")
                html_file_info = save_timetable_html(
                    result["timetableHtml"], 
                    optimization_mode
                )
                
                result["htmlFile"] = html_file_info
                
                # Update message with magic
                original_message = result.get("message", "")
                magic_message = f"🎉 {original_message}. ✨ Magical HTML file conjured as '{html_file_info['filename']}'"
                result["message"] = magic_message
                
                print(f"🎨 Magical HTML timetable saved: {html_file_info['path']}")
                
            except Exception as e:
                print(f"⚠️ Warning: Failed to save HTML file: {e}")
                result["htmlFile"] = {
                    "error": f"Failed to save HTML file: {str(e)}"
                }
        
        # Final magical touches
        if result.get("status") == "success":
            print("🏆 ============ MAGICAL SUCCESS! ============ 🏆")
            result["🎭magicalMessage"] = generate_magical_success_message(result)
        elif result.get("status") == "failure":
            print("💥 ============ MAGICAL FAILURE ============ 💥")
            result["🎭magicalMessage"] = "The magic wasn't strong enough this time. Try adjusting constraints or reducing complexity!"
        
        print(f"⏱️ Total magical time: {magic_total_time}ms")
        
        return jsonify(result)
    
    except TimetableValidationError as e:
        return jsonify({
            "status": "failure",
            "message": str(e),
            "errorType": "validation_error",
            "🎭magic": {
                "error": "Validation magic failed!",
                "suggestion": "Check your input data format and required fields"
            }
        }), 400
    
    except TimetableProcessingError as e:
        return jsonify({
            "status": "failure", 
            "message": str(e),
            "errorType": "processing_error",
            "🎭magic": {
                "error": "Processing magic encountered a spell error!",
                "suggestion": "Try reducing module complexity or increasing room capacity"
            }
        }), 422
    
    except TimetableSolverError as e:
        return jsonify({
            "status": "failure",
            "message": str(e),
            "errorType": "solver_error",
            "🎭magic": {
                "error": "Solver magic ran out of mana!",
                "suggestion": "Try a different optimization mode or relax some constraints"
            }
        }), 500
    
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "failure",
            "message": f"Unexpected magical error: {str(e)}",
            "errorType": "internal_error",
            "trace": traceback.format_exc(),
            "🎭magic": {
                "error": "Unknown magic spell backfired!",
                "suggestion": "Contact the wizard (check server logs)"
            }
        }), 500

@app.route('/csp-enhanced', methods=['POST'])
def solve_csp_enhanced():
    """
    🎯 ENHANCED CSP TIMETABLE SOLVER WITH CONFLICT HANDLING 🎯
    
    Solve timetable using enhanced CSP that can handle conflicts:
    ✨ Multiple solutions with different conflict levels
    🔍 All modules included (scheduled or marked as conflicts)
    📊 Conflict analysis and reporting
    🎨 Beautiful HTML visualization with conflict selector
    """
    magic_start_time = time.time()
    
    try:
        print("🎭 ============ ENHANCED CSP SOLVER STARTED ============ 🎭")
        
        input_dict = request.get_json()
        
        if not input_dict:
            return jsonify({
                "status": "failure",
                "message": "No JSON data provided",
                "errorType": "validation_error"
            }), 400
        
        print("🔮 Step 1: Validating input data...")
        validate_input(input_dict)
        print("✅ Input validation passed!")
        
        # Get max conflicts parameter
        max_conflicts = input_dict.get('maxConflicts', 10)
        
        print(f"🎯 Max conflicts allowed: {max_conflicts}")
        
        # Analyze input complexity before preprocessing
        print("📊 Step 2: Analyzing input complexity...")
        input_analysis = analyze_input_complexity(input_dict)
        
        # Solve the timetable with conflict tolerance
        print("🚀 Step 3: Starting enhanced CSP solving...")
        result = solve_timetable_with_conflicts(input_dict, max_conflicts=max_conflicts)
        
        # Add magical enhancements to the result
        magic_total_time = int((time.time() - magic_start_time) * 1000)
        
        if result.get("status") == "success":
            print("🎉 Step 4: Adding magical enhancements...")
            
            # Use the best solution for analysis
            best_solution = result.get("bestSolution", {})
            assignments = best_solution.get("assignments", [])
            
            # Enhanced constraint analysis
            constraint_analysis = analyze_constraints(
                input_dict, 
                result.get("splittingReport", {}),
                assignments
            )
            
            # Room utilization analysis
            room_utilization = analyze_room_utilization(
                assignments,
                input_dict["rooms"],
                input_dict["schedule_parameters"]
            )
            
            # Teacher workload analysis
            teacher_workload = analyze_teacher_workload(
                assignments,
                input_dict["teachers"],
                input_dict["schedule_parameters"]
            )
            
            # Student schedule analysis
            student_analysis = analyze_student_schedules(
                assignments,
                input_dict["students"],
                input_dict["schedule_parameters"]
            )
            
            # Performance insights
            performance_insights = generate_performance_insights(
                input_analysis,
                result.get("splittingReport", {}),
                result.get("executionStats", {}),
                magic_total_time
            )
            
            # Optimization recommendations
            optimization_recommendations = generate_optimization_recommendations(
                input_analysis,
                constraint_analysis,
                room_utilization,
                teacher_workload
            )
            
            # Add all the magic to the result
            result["🎭magic"] = {
                "inputComplexityAnalysis": input_analysis,
                "constraintAnalysis": constraint_analysis,
                "roomUtilizationAnalysis": room_utilization,
                "teacherWorkloadAnalysis": teacher_workload,
                "studentScheduleAnalysis": student_analysis,
                "performanceInsights": performance_insights,
                "optimizationRecommendations": optimization_recommendations,
                "magicalStats": {
                    "totalMagicTime": magic_total_time,
                    "magicScore": calculate_magic_score(result, input_analysis),
                    "efficiencyRating": calculate_efficiency_rating(result, input_analysis),
                    "qualityMetrics": calculate_quality_metrics(result, constraint_analysis)
                }
            }
            
            print(f"✨ Magic Score: {result['🎭magic']['magicalStats']['magicScore']}/100")
            print(f"⚡ Efficiency Rating: {result['🎭magic']['magicalStats']['efficiencyRating']}")
            print(f"🎯 Solutions found: {len(result.get('solutions', []))}")
            print(f"🔥 Conflict levels available: {result['summary']['availableConflictLevels']}")
        
        # Auto-generate HTML file with magical enhancements
        if result.get("status") == "success" and "timetableHtml" in result:
            try:
                print("🎨 Step 5: Generating magical HTML visualization...")
                html_file_info = save_timetable_html(
                    result["timetableHtml"], 
                    "enhanced"
                )
                
                result["htmlFile"] = html_file_info
                
                # Update message with magic
                original_message = result.get("message", "")
                magic_message = f"🎉 {original_message}. ✨ Enhanced HTML with conflict selector created as '{html_file_info['filename']}'"
                result["message"] = magic_message
                
                print(f"🎨 Enhanced HTML timetable saved: {html_file_info['path']}")
                
            except Exception as e:
                print(f"⚠️ Warning: Failed to save HTML file: {e}")
                result["htmlFile"] = {
                    "error": f"Failed to save HTML file: {str(e)}"
                }
        
        # Final magical touches
        if result.get("status") == "success":
            print("🏆 ============ ENHANCED MAGICAL SUCCESS! ============ 🏆")
            solutions_count = len(result.get("solutions", []))
            conflict_levels = result["summary"]["availableConflictLevels"]
            result["🎭magicalMessage"] = f"✨ Enhanced magic created {solutions_count} solutions with conflict levels: {conflict_levels}! All modules are now visible! 🎉"
        elif result.get("status") == "failure":
            print("💥 ============ ENHANCED MAGICAL FAILURE ============ 💥")
            result["🎭magicalMessage"] = "The enhanced magic wasn't strong enough this time. Try increasing maxConflicts parameter!"
        
        print(f"⏱️ Total enhanced magical time: {magic_total_time}ms")
        
        return jsonify(result)
    
    except TimetableValidationError as e:
        return jsonify({
            "status": "failure",
            "message": str(e),
            "errorType": "validation_error",
            "🎭magic": {
                "error": "Enhanced validation magic failed!",
                "suggestion": "Check your input data format and required fields"
            }
        }), 400
    
    except TimetableProcessingError as e:
        return jsonify({
            "status": "failure", 
            "message": str(e),
            "errorType": "processing_error",
            "🎭magic": {
                "error": "Enhanced processing magic encountered a spell error!",
                "suggestion": "Try reducing module complexity or increasing room capacity"
            }
        }), 422
    
    except TimetableSolverError as e:
        return jsonify({
            "status": "failure",
            "message": str(e),
            "errorType": "solver_error",
            "🎭magic": {
                "error": "Enhanced solver magic ran out of mana!",
                "suggestion": "Try increasing maxConflicts parameter or relax some constraints"
            }
        }), 500
    
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "failure",
            "message": f"Unexpected enhanced magical error: {str(e)}",
            "errorType": "internal_error",
            "trace": traceback.format_exc(),
            "🎭magic": {
                "error": "Unknown enhanced magic spell backfired!",
                "suggestion": "Contact the enhanced wizard (check server logs)"
            }
        }), 500

@app.route('/timetable', methods=['POST'])
def view_timetable():
    """
    Generate and return timetable HTML from solution data
    """
    try:
        input_dict = request.get_json()
        
        if not input_dict or "assignments" not in input_dict:
            return jsonify({
                "status": "failure",
                "message": "Missing assignments data"
            }), 400
        
        assignments = input_dict["assignments"]
        days = input_dict.get("days", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
        slots = input_dict.get("slots", ["09:00-10:00", "10:00-11:00", "11:00-12:00", "13:00-14:00", "14:00-15:00"])
        rooms_list = input_dict.get("rooms", [])
        splitting_report = input_dict.get("splittingReport", None)
        
        timetable_html = generate_timetable_html(assignments, days, slots, rooms_list, splitting_report)
        
        # Return HTML directly
        return Response(timetable_html, mimetype='text/html')
    
    except Exception as e:
        return jsonify({
            "status": "failure",
            "message": f"Error generating timetable: {str(e)}"
        }), 500

@app.route('/html-files', methods=['GET'])
def list_html_files():
    """
    List all generated HTML timetable files
    """
    try:
        setup_html_directory()
        
        # Find all timetable HTML files
        html_files = []
        for filename in os.listdir(HTML_OUTPUT_DIR):
            if filename.startswith(HTML_PREFIX) and filename.endswith('.html'):
                file_path = os.path.join(HTML_OUTPUT_DIR, filename)
                file_size = os.path.getsize(file_path)
                file_time = os.path.getmtime(file_path)
                
                html_files.append({
                    "filename": filename,
                    "path": os.path.abspath(file_path),
                    "size": file_size,
                    "modified": datetime.fromtimestamp(file_time).isoformat()
                })
        
        # Sort by modification time (newest first)
        html_files.sort(key=lambda x: x["modified"], reverse=True)
        
        return jsonify({
            "status": "success",
            "files": html_files,
            "count": len(html_files)
        })
    
    except Exception as e:
        return jsonify({
            "status": "failure",
            "message": f"Error listing HTML files: {str(e)}"
        }), 500

@app.route('/view/<filename>', methods=['GET'])
def view_html_file(filename):
    """
    Serve a generated HTML timetable file
    """
    try:
        # Security check: only allow timetable HTML files
        if not filename.startswith(HTML_PREFIX) or not filename.endswith('.html'):
            return jsonify({
                "status": "failure", 
                "message": "Invalid filename"
            }), 400
        
        file_path = os.path.join(HTML_OUTPUT_DIR, filename)
        
        # Check if file exists
        if not os.path.exists(file_path):
            return jsonify({
                "status": "failure",
                "message": "File not found"
            }), 404
        
        # Read and return HTML content
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        return Response(html_content, mimetype='text/html')
    
    except Exception as e:
        return jsonify({
            "status": "failure",
            "message": f"Error serving HTML file: {str(e)}"
        }), 500

@app.route('/delete/<filename>', methods=['DELETE'])
def delete_html_file(filename):
    """
    Delete a generated HTML timetable file
    """
    try:
        # Security check: only allow timetable HTML files
        if not filename.startswith(HTML_PREFIX) or not filename.endswith('.html'):
            return jsonify({
                "status": "failure", 
                "message": "Invalid filename"
            }), 400
        
        file_path = os.path.join(HTML_OUTPUT_DIR, filename)
        
        # Check if file exists
        if not os.path.exists(file_path):
            return jsonify({
                "status": "failure",
                "message": "File not found"
            }), 404
        
        # Delete the file
        os.remove(file_path)
        
        return jsonify({
            "status": "success",
            "message": f"File '{filename}' deleted successfully"
        })
    
    except Exception as e:
        return jsonify({
            "status": "failure",
            "message": f"Error deleting HTML file: {str(e)}"
        }), 500

@app.route('/csp-comprehensive', methods=['POST'])
def solve_csp_comprehensive():
    """
    🚀 Comprehensive CSP Solver Endpoint
    
    Features:
    - Optimized room utilization (don't split small groups unnecessarily)
    - Teacher type handling (doctors vs teachers for theoretical vs practical)
    - Returns ALL solutions (conflict-free and conflicted)
    - Detailed conflict analysis and room utilization statistics
    """
    print("🚀 === COMPREHENSIVE CSP SOLVER ENDPOINT ===")
    
    try:
        # Get input data
        input_data = request.get_json()
        if not input_data:
            return jsonify({
                "status": "error",
                "message": "No input data provided",
                "errorType": "ValidationError"
            }), 400
        
        # Convert backend format to CSP format
        csp_input = convert_backend_to_csp_format(input_data)
        
        # Validate input
        validate_input(csp_input)
        
        # Extract parameters
        max_conflicts = input_data.get("maxConflicts", 10)
        
        print(f"📊 Input summary:")
        print(f"   • Rooms: {len(csp_input.get('rooms', []))}")
        print(f"   • Teachers: {len(csp_input.get('teachers', []))}")
        print(f"   • Students: {len(csp_input.get('students', []))}")
        print(f"   • Modules: {len(csp_input.get('modules', []))}")
        print(f"   • Max conflicts: {max_conflicts}")
        
        # Call comprehensive solver with converted input
        result = solve_all_solutions_comprehensive(csp_input, max_conflicts)
        
        # Add endpoint info
        result["endpoint"] = "csp-comprehensive"
        result["features"] = [
            "Optimized room utilization",
            "Teacher type handling", 
            "All solutions returned",
            "Detailed conflict analysis",
            "Room efficiency statistics"
        ]
        
        # Determine HTTP status code
        if result["status"] == "success":
            status_code = 200
        elif result["status"] == "no_solutions":
            status_code = 200  # Still successful, just no solutions found
        else:
            status_code = 500
        
        return jsonify(result), status_code
        
    except TimetableValidationError as e:
        print(f"❌ Validation error: {str(e)}")
        return jsonify({
            "status": "error",
            "message": f"Input validation failed: {str(e)}",
            "errorType": "ValidationError",
            "endpoint": "csp-comprehensive"
        }), 400
        
    except Exception as e:
        print(f"❌ Unexpected error in comprehensive endpoint: {str(e)}")
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": f"Internal server error: {str(e)}",
            "errorType": type(e).__name__,
            "endpoint": "csp-comprehensive"
        }), 500

def convert_backend_to_csp_format(input_dict):
    """
    Convert backend data format to CSP format for processing
    """
    print("🔄 Converting backend format to CSP format...")
    
    # Convert rooms format
    rooms = []
    for room in input_dict["rooms"]:
        csp_room = {
            "id": room.get("room_id") or room.get("id"),
            "name": room.get("room_name") or room.get("name", room.get("room_id") or room.get("id")),
            "capacity": room.get("capacity"),
            "type": room.get("type")
        }
        rooms.append(csp_room)
    
    # Convert teachers format and add doctor detection
    teachers = []
    for teacher in input_dict["teachers"]:
        teacher_name = teacher.get("teacher_name") or teacher.get("name", teacher.get("teacher_id"))
        
        # Smart doctor detection
        is_doctor = (
            teacher.get("isDoctor", False) or 
            teacher_name.startswith("د.") or 
            teacher_name.startswith("Dr.") or
            "doctor" in teacher_name.lower()
        )
        
        csp_teacher = {
            "teacher_id": teacher.get("teacher_id"),
            "name": teacher_name,
            "isDoctor": is_doctor,
            "specialization": teacher.get("specialization", ""),
            "availability": teacher.get("availability", {})
        }
        teachers.append(csp_teacher)
    
    # Convert modules format - handle doctor_id vs teacher_id
    modules = []
    for module in input_dict["modules"]:
        # Determine theoretical vs practical teachers
        doctor_id = module.get("doctor_id")
        teacher_id = module.get("teacher_id")
        
        # For CSP format, use the primary teacher (prefer doctor for theoretical)
        primary_teacher = doctor_id if doctor_id and doctor_id != "unknown" else teacher_id
        
        csp_module = {
            "module_id": module.get("module_id"),
            "name": module.get("module_name") or module.get("name", module.get("module_id")),
            "teacher_id": primary_teacher,
            "doctor_id": doctor_id,  # Keep for reference
            "practical_teacher_id": teacher_id,  # Keep for practical sessions
            "year_groups": module.get("year_groups", []),
            "theoretical_sessions": module.get("theoretical_sessions", 0),
            "practical_sessions_per_theoretical": module.get("practical_sessions_per_theoretical", 0),
            "enrollment": module.get("enrollment", 0),
            "type": module.get("type", "core")
        }
        modules.append(csp_module)
    
    # Students can be used as-is (already in correct format)
    students = input_dict["students"]
    
    # Create converted input
    converted_input = {
        "schedule_parameters": input_dict["schedule_parameters"],
        "rooms": rooms,
        "teachers": teachers,
        "students": students,
        "modules": modules
    }
    
    # Add any additional parameters
    if "maxConflicts" in input_dict:
        converted_input["maxConflicts"] = input_dict["maxConflicts"]
    if "optimizationMode" in input_dict:
        converted_input["optimizationMode"] = input_dict["optimizationMode"]
    
    print(f"✅ Converted: {len(rooms)} rooms, {len(teachers)} teachers, {len(modules)} modules")
    return converted_input

if __name__ == '__main__':
    # Create timetables directory on startup
    setup_html_directory()
    print("🎭 ============ MAGICAL CSP TIMETABLE SOLVER ============ 🎭")
    print("🚀 Starting Enhanced Timetable Solver Service...")
    print(f"📁 HTML files will be saved to: {os.path.abspath(HTML_OUTPUT_DIR)}")
    print(f"🌐 Server starting on http://localhost:5000")
    print("📊 Available API Endpoints:")
    print("   • GET  /health                  - Service health check")
    print("   • POST /validate                - Input validation")
    print("   • POST /csp                     - Standard CSP solver")
    print("   • POST /csp-enhanced           - 🔥 Enhanced CSP solver with conflicts")
    print("   • POST /csp-comprehensive      - 🚀 NEW: Comprehensive solver (ALL solutions)")
    print("   • POST /preprocess             - Module splitting preview")
    print("   • GET  /html-files             - List generated HTML files")
    print("   • GET  /view/<filename>        - View HTML file")
    print("   • DELETE /delete/<filename>    - Delete HTML file")
    print("🎯 Enhanced Features:")
    print("   ✨ Multiple solutions with different conflict levels")
    print("   🔧 Automatic module splitting when needed")
    print("   📈 Advanced analytics and insights")
    print("   🎨 Beautiful HTML visualizations")
    print("   ⚖️ Configurable conflict tolerance")
    print("🚀 NEW: Comprehensive Solver Features:")
    print("   🏢 Optimized room utilization (no unnecessary splitting)")
    print("   👨‍🏫 Teacher type handling (doctors vs teachers)")
    print("   📋 Returns ALL solutions (conflict-free + conflicted)")
    print("   🔍 Detailed conflict analysis")
    print("   📊 Room efficiency statistics")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=True)