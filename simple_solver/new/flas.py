# #!/usr/bin/env python3
# """
# Enhanced Flask API for Intelligent Timetable Scheduler with Conflict Recommendations
# ===================================================================================
# """

# from flask import Flask, request, jsonify
# from flask_cors import CORS
# import json
# import math
# from dataclasses import dataclass
# from typing import Dict, List, Optional, Tuple, Set
# from collections import defaultdict
# import copy

# app = Flask(__name__)
# CORS(app)  # Enable CORS for all routes

# @dataclass
# class Recommendation:
#     type: str  # 'teacher_availability', 'room_capacity', 'room_type', 'general', 'teacher_reassignment'
#     priority: str  # 'high', 'medium', 'low'
#     action: str  # Short description of the action
#     details: str  # Detailed explanation
#     alternatives: List[str]  # Alternative solutions

# @dataclass
# class ScheduleSlot:
#     day: str
#     time: str
#     room_id: str
#     room_name: str
#     module_id: str
#     module_name: str
#     teacher_id: str
#     teacher_name: str
#     doctor_id: str
#     doctor_name: str
#     enrollment: int
#     branch_type: str
#     is_split_module: bool = False
#     original_module_id: str = None

# @dataclass
# class Conflict:
#     type: str
#     description: str
#     module_id: str
#     day: str = None
#     time: str = None
#     details: dict = None
#     recommendations: List[Recommendation] = None

# class IntelligentTimetableScheduler:
#     def __init__(self, data_dict):
#         """Initialize scheduler with data"""
#         self.data = copy.deepcopy(data_dict)
        
#         self.days = self.data['schedule_parameters']['days']
#         self.time_slots = list(set(self.data['schedule_parameters']['time_slots']))
#         self.time_slots.sort()
        
#         # Create lookup dictionaries
#         self.rooms = {room['room_id']: room for room in self.data['rooms']}
#         self.teachers = {teacher['teacher_id']: teacher for teacher in self.data['teachers']}
#         self.modules = {module['module_id']: module for module in self.data['modules']}
        
#         # Track original modules before splitting
#         self.original_modules = copy.deepcopy(self.modules)
        
#         # Initialize schedule and conflicts
#         self.schedule = []
#         self.conflicts = []
#         self.scheduled_modules = set()
#         self.split_modules = []
        
#         # Track assignments for conflict detection
#         self.teacher_schedule = defaultdict(set)
#         self.room_schedule = defaultdict(set)

#     def get_max_room_capacity(self, branch_type: str) -> int:
#         """Get maximum room capacity for given branch type"""
#         if branch_type == 'theoretical':
#             suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'theoretical']
#         elif branch_type == 'practical':
#             suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'lab']
#         else:
#             return 0
        
#         return max([r['capacity'] for r in suitable_rooms]) if suitable_rooms else 0

#     def get_suitable_rooms(self, module: dict) -> List[dict]:
#         """Get all suitable rooms for a module"""
#         suitable_rooms = []
#         for room in self.data['rooms']:
#             if self.is_room_suitable(room['room_id'], module):
#                 suitable_rooms.append(room)
#         return suitable_rooms

#     def get_teacher_available_slots(self, teacher_id: str) -> List[Tuple[str, str]]:
#         """Get all available time slots for a teacher"""
#         available_slots = []
#         teacher = self.teachers.get(teacher_id)
#         if not teacher:
#             return available_slots
        
#         for day in self.days:
#             for time in self.time_slots:
#                 if teacher.get('availability', {}).get(day, {}).get(time, False):
#                     if (day, time) not in self.teacher_schedule[teacher_id]:
#                         available_slots.append((day, time))
        
#         return available_slots

#     def get_alternative_teachers(self, module: dict) -> List[dict]:
#         """Find alternative teachers who could teach this module"""
#         alternatives = []
#         current_teacher_id = module['teacher_id']
        
#         for teacher in self.data['teachers']:
#             if teacher['teacher_id'] == current_teacher_id:
#                 continue
            
#             # Check if teacher has availability
#             available_slots = self.get_teacher_available_slots(teacher['teacher_id'])
#             if available_slots:
#                 alternatives.append({
#                     'teacher_id': teacher['teacher_id'],
#                     'teacher_name': teacher['teacher_name'],
#                     'available_slots': len(available_slots),
#                     'best_slots': available_slots[:3]  # Show first 3 best slots
#                 })
        
#         # Sort by availability (most available first)
#         alternatives.sort(key=lambda x: x['available_slots'], reverse=True)
#         return alternatives[:3]  # Return top 3 alternatives

#     def analyze_scheduling_conflict(self, module: dict) -> List[Recommendation]:
#         """Analyze why a module couldn't be scheduled and provide recommendations"""
#         recommendations = []
#         teacher_id = module['teacher_id']
#         teacher = self.teachers.get(teacher_id)
        
#         # Check teacher availability
#         available_slots = self.get_teacher_available_slots(teacher_id)
#         suitable_rooms = self.get_suitable_rooms(module)
        
#         # 1. Teacher Availability Issues
#         if not available_slots:
#             recommendations.append(Recommendation(
#                 type="teacher_availability",
#                 priority="high",
#                 action=f"Expand availability for {module['teacher_name']}",
#                 details=f"Teacher {module['teacher_name']} has no available time slots. Consider adding more availability hours.",
#                 alternatives=[
#                     f"Add availability during: {', '.join([f'{day} {time}' for day in self.days for time in self.time_slots[:2]])}",
#                     "Reduce other teaching commitments for this teacher",
#                     "Consider part-time schedule adjustments"
#                 ]
#             ))
        
#         # 2. Room Capacity Issues
#         if not suitable_rooms:
#             max_theoretical = max([r['capacity'] for r in self.data['rooms'] if r.get('type') == 'theoretical'], default=0)
#             max_lab = max([r['capacity'] for r in self.data['rooms'] if r.get('type') == 'lab'], default=0)
#             max_capacity = max_theoretical if module['branch_type'] == 'theoretical' else max_lab
            
#             if module['enrollment'] > max_capacity:
#                 recommendations.append(Recommendation(
#                     type="room_capacity",
#                     priority="high",
#                     action=f"Split module or increase room capacity",
#                     details=f"Module enrollment ({module['enrollment']}) exceeds maximum room capacity ({max_capacity})",
#                     alternatives=[
#                         f"Automatically split into {math.ceil(module['enrollment'] / max_capacity)} sections",
#                         f"Add larger {module['branch_type']} rooms with capacity ≥ {module['enrollment']}",
#                         f"Reduce enrollment to ≤ {max_capacity} students"
#                     ]
#                 ))
#             else:
#                 # Room type mismatch
#                 room_types_available = list(set([r['type'] for r in self.data['rooms']]))
#                 needed_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
                
#                 recommendations.append(Recommendation(
#                     type="room_type",
#                     priority="medium",
#                     action=f"Add {needed_type} rooms",
#                     details=f"No suitable {needed_type} rooms available for {module['branch_type']} module",
#                     alternatives=[
#                         f"Add {needed_type} rooms with capacity ≥ {module['enrollment']}",
#                         f"Convert existing {room_types_available[0] if room_types_available else 'general'} rooms to {needed_type}",
#                         f"Consider online/hybrid delivery for this module"
#                     ]
#                 ))
        
#         # 3. Scheduling Conflicts (rooms/teachers busy)
#         elif suitable_rooms and available_slots:
#             # Check if specific time/room combinations are the issue
#             busy_slots = []
#             for day, time in available_slots:
#                 rooms_available = [r for r in suitable_rooms 
#                                  if (day, time) not in self.room_schedule[r['room_id']]]
#                 if not rooms_available:
#                     busy_slots.append(f"{day} {time}")
            
#             if busy_slots:
#                 recommendations.append(Recommendation(
#                     type="general",
#                     priority="medium",
#                     action="Reschedule conflicting modules",
#                     details=f"Teacher is available but all suitable rooms are occupied during available times",
#                     alternatives=[
#                         f"Move existing modules from these times: {', '.join(busy_slots[:3])}",
#                         f"Add more {module['branch_type']} rooms",
#                         f"Extend teacher availability beyond: {', '.join(busy_slots[:2])}"
#                     ]
#                 ))
        
#         # 4. Teacher Reassignment Recommendations
#         alternative_teachers = self.get_alternative_teachers(module)
#         if alternative_teachers:
#             best_alt = alternative_teachers[0]
#             recommendations.append(Recommendation(
#                 type="teacher_reassignment",
#                 priority="low",
#                 action=f"Consider alternative teachers",
#                 details=f"Alternative teachers available with better scheduling flexibility",
#                 alternatives=[
#                     f"Assign to {alt['teacher_name']} (has {alt['available_slots']} free slots)" 
#                     for alt in alternative_teachers[:2]
#                 ] + [f"Current teacher {module['teacher_name']} could swap with less constrained teachers"]
#             ))
        
#         # 5. Time Slot Optimization
#         if available_slots:
#             optimal_times = []
#             for day, time in available_slots[:3]:
#                 rooms_free = len([r for r in suitable_rooms 
#                                 if (day, time) not in self.room_schedule[r['room_id']]])
#                 if rooms_free > 0:
#                     optimal_times.append(f"{day} {time} ({rooms_free} rooms free)")
            
#             if optimal_times:
#                 recommendations.append(Recommendation(
#                     type="general",
#                     priority="low",
#                     action="Optimize scheduling order",
#                     details="Consider scheduling this module earlier in the process",
#                     alternatives=[
#                         f"Best available slots: {', '.join(optimal_times)}",
#                         "Prioritize this module due to limited options",
#                         "Schedule less constrained modules later"
#                     ]
#                 ))
        
#         return recommendations

#     def split_module_by_capacity(self, module: dict) -> List[dict]:
#         """Split a module into smaller branches based on room capacity"""
#         max_capacity = self.get_max_room_capacity(module['branch_type'])
#         if max_capacity == 0 or module['enrollment'] <= max_capacity:
#             return [module]
        
#         num_branches = math.ceil(module['enrollment'] / max_capacity)
#         students_per_branch = math.ceil(module['enrollment'] / num_branches)
        
#         split_modules = []
#         parent_module_name = module['parent_module']
        
#         if module['branch_type'] == 'theoretical':
#             for i in range(num_branches):
#                 branch_id = f"C{i+1}"
#                 new_module = copy.deepcopy(module)
#                 new_module['module_id'] = f"{parent_module_name}_{branch_id}"
#                 new_module['module_name'] = f"{parent_module_name}_{branch_id}"
#                 new_module['module_code'] = f"{module['module_code'].split('_')[0]}_{branch_id}"
#                 new_module['enrollment'] = min(students_per_branch, module['enrollment'] - i * students_per_branch)
#                 new_module['original_module_id'] = module['module_id']
#                 new_module['is_split'] = True
#                 new_module['split_index'] = i + 1
#                 split_modules.append(new_module)
        
#         elif module['branch_type'] == 'practical':
#             original_id_parts = module['module_id'].split('_')
#             theoretical_branch = 1
#             try:
#                 if len(original_id_parts) >= 2 and original_id_parts[-1].startswith('C'):
#                     practical_code = original_id_parts[-1]
#                     if len(practical_code) >= 3:
#                         theoretical_branch = int(practical_code[1])
#             except:
#                 theoretical_branch = 1
            
#             for i in range(num_branches):
#                 branch_id = f"C{theoretical_branch}{i+1}"
#                 new_module = copy.deepcopy(module)
#                 new_module['module_id'] = f"{parent_module_name}_{branch_id}"
#                 new_module['module_name'] = f"{parent_module_name}_{branch_id}"
#                 new_module['module_code'] = f"{module['module_code'].split('_')[0]}_{branch_id}"
#                 new_module['enrollment'] = min(students_per_branch, module['enrollment'] - i * students_per_branch)
#                 new_module['original_module_id'] = module['module_id']
#                 new_module['is_split'] = True
#                 new_module['split_index'] = i + 1
#                 split_modules.append(new_module)
        
#         return split_modules

#     def auto_split_oversized_modules(self):
#         """Automatically split modules that exceed maximum room capacity"""
#         modules_to_split = []
#         for module in self.data['modules']:
#             if module['enrollment'] == 0:
#                 continue
                
#             max_capacity = self.get_max_room_capacity(module['branch_type'])
#             if module['enrollment'] > max_capacity:
#                 modules_to_split.append(module)
        
#         if not modules_to_split:
#             return
        
#         new_modules = []
#         split_info = []
        
#         for module in modules_to_split:
#             max_capacity = self.get_max_room_capacity(module['branch_type'])
#             num_branches = math.ceil(module['enrollment'] / max_capacity)
            
#             split_modules = self.split_module_by_capacity(module)
#             new_modules.extend(split_modules)
            
#             split_info.append({
#                 'original': module,
#                 'split_modules': split_modules,
#                 'reason': f"Enrollment {module['enrollment']} > max capacity {max_capacity}"
#             })
        
#         # Update modules list
#         remaining_modules = [m for m in self.data['modules'] if m not in modules_to_split]
#         self.data['modules'] = remaining_modules + new_modules
#         self.modules = {module['module_id']: module for module in self.data['modules']}
#         self.split_modules = split_info

#     def calculate_teacher_availability_score(self, teacher_id: str) -> int:
#         """Calculate how many time slots a teacher is available"""
#         teacher = self.teachers.get(teacher_id)
#         if not teacher:
#             return 0
        
#         available_slots = 0
#         for day in self.days:
#             for time in self.time_slots:
#                 if teacher.get('availability', {}).get(day, {}).get(time, False):
#                     available_slots += 1
        
#         return available_slots

#     def is_teacher_available(self, teacher_id: str, day: str, time: str) -> bool:
#         """Check if teacher is available at given day/time"""
#         teacher = self.teachers.get(teacher_id)
#         if not teacher:
#             return False
        
#         availability = teacher.get('availability', {})
#         day_availability = availability.get(day, {})
#         return day_availability.get(time, False)

#     def is_room_suitable(self, room_id: str, module: dict) -> bool:
#         """Check if room is suitable for the module type and capacity"""
#         room = self.rooms.get(room_id)
#         if not room:
#             return False
        
#         if room['capacity'] < module['enrollment']:
#             return False
        
#         if module['branch_type'] == 'practical' and room['type'] != 'lab':
#             return False
#         elif module['branch_type'] == 'theoretical' and room['type'] != 'theoretical':
#             return False
        
#         return True

#     def is_slot_available(self, day: str, time: str, teacher_id: str, room_id: str) -> bool:
#         """Check if both teacher and room are available at the given slot"""
#         teacher_key = (day, time)
#         room_key = (day, time)
        
#         if teacher_key in self.teacher_schedule[teacher_id]:
#             return False
#         if room_key in self.room_schedule[room_id]:
#             return False
        
#         return True

#     def find_available_slot(self, module: dict) -> Optional[Tuple[str, str, str]]:
#         """Find an available (day, time, room) slot for the module"""
#         teacher_id = module['teacher_id']
#         suitable_rooms = [room_id for room_id, room in self.rooms.items() 
#                          if self.is_room_suitable(room_id, module)]
        
#         if not suitable_rooms:
#             return None
        
#         for day in self.days:
#             for time in self.time_slots:
#                 if not self.is_teacher_available(teacher_id, day, time):
#                     continue
                
#                 for room_id in suitable_rooms:
#                     if self.is_slot_available(day, time, teacher_id, room_id):
#                         return day, time, room_id
        
#         return None

#     def schedule_module(self, module: dict) -> bool:
#         """Attempt to schedule a single module"""
#         if module['enrollment'] == 0:
#             return True
        
#         slot = self.find_available_slot(module)
#         if not slot:
#             # Analyze conflict and generate recommendations
#             recommendations = self.analyze_scheduling_conflict(module)
            
#             # Create conflict record with recommendations
#             conflict = Conflict(
#                 type="scheduling_conflict",
#                 description=f"Cannot schedule {module['module_name']}",
#                 module_id=module['module_id'],
#                 details={
#                     'teacher_name': module['teacher_name'],
#                     'enrollment': module['enrollment'],
#                     'branch_type': module['branch_type']
#                 },
#                 recommendations=recommendations
#             )
#             self.conflicts.append(conflict)
#             return False
        
#         day, time, room_id = slot
#         room = self.rooms[room_id]
        
#         # Create schedule entry
#         schedule_slot = ScheduleSlot(
#             day=day,
#             time=time,
#             room_id=room_id,
#             room_name=room['room_name'],
#             module_id=module['module_id'],
#             module_name=module['module_name'],
#             teacher_id=module['teacher_id'],
#             teacher_name=module['teacher_name'],
#             doctor_id=module['doctor_id'],
#             doctor_name=module['doctor_name'],
#             enrollment=module['enrollment'],
#             branch_type=module['branch_type'],
#             is_split_module=module.get('is_split', False),
#             original_module_id=module.get('original_module_id')
#         )
        
#         self.schedule.append(schedule_slot)
#         self.scheduled_modules.add(module['module_id'])
        
#         # Update tracking
#         self.teacher_schedule[module['teacher_id']].add((day, time))
#         self.room_schedule[room_id].add((day, time))
        
#         return True

#     def create_intelligent_schedule(self) -> bool:
#         """Create schedule with intelligent auto-splitting"""
#         # Auto-split oversized modules
#         self.auto_split_oversized_modules()
        
#         # Reset scheduling state
#         self.schedule = []
#         self.conflicts = []
#         self.scheduled_modules = set()
#         self.teacher_schedule = defaultdict(set)
#         self.room_schedule = defaultdict(set)
        
#         # Get active modules
#         active_modules = [m for m in self.data['modules'] if m['enrollment'] > 0]
        
#         # Sort by constraint level (most constrained first)
#         active_modules.sort(key=lambda x: (
#             self.calculate_teacher_availability_score(x['teacher_id']),
#             -x['enrollment']
#         ))
        
#         # Schedule modules
#         for module in active_modules:
#             self.schedule_module(module)
        
#         return len(self.conflicts) == 0

#     def export_results(self) -> dict:
#         """Export complete results with recommendations"""
#         # Convert dataclasses to dicts
#         schedule_data = []
#         for slot in self.schedule:
#             schedule_data.append({
#                 'day': slot.day,
#                 'time': slot.time,
#                 'room_id': slot.room_id,
#                 'room_name': slot.room_name,
#                 'module_id': slot.module_id,
#                 'module_name': slot.module_name,
#                 'teacher_id': slot.teacher_id,
#                 'teacher_name': slot.teacher_name,
#                 'doctor_id': slot.doctor_id,
#                 'doctor_name': slot.doctor_name,
#                 'enrollment': slot.enrollment,
#                 'branch_type': slot.branch_type,
#                 'is_split_module': slot.is_split_module,
#                 'original_module_id': slot.original_module_id
#             })
        
#         conflicts_data = []
#         for conflict in self.conflicts:
#             recommendations_data = []
#             if conflict.recommendations:
#                 for rec in conflict.recommendations:
#                     recommendations_data.append({
#                         'type': rec.type,
#                         'priority': rec.priority,
#                         'action': rec.action,
#                         'details': rec.details,
#                         'alternatives': rec.alternatives
#                     })
            
#             conflicts_data.append({
#                 'type': conflict.type,
#                 'description': conflict.description,
#                 'module_id': conflict.module_id,
#                 'day': conflict.day,
#                 'time': conflict.time,
#                 'details': conflict.details,
#                 'recommendations': recommendations_data
#             })
        
#         split_data = []
#         for info in self.split_modules:
#             split_data.append({
#                 'original_module': {
#                     'module_id': info['original']['module_id'],
#                     'module_name': info['original']['module_name'],
#                     'enrollment': info['original']['enrollment']
#                 },
#                 'split_branches': [
#                     {
#                         'module_id': split_mod['module_id'],
#                         'module_name': split_mod['module_name'],
#                         'enrollment': split_mod['enrollment']
#                     } for split_mod in info['split_modules']
#                 ],
#                 'reason': info['reason']
#             })
        
#         total_original_modules = len([m for m in self.original_modules.values() if m['enrollment'] > 0])
#         total_current_modules = len([m for m in self.data['modules'] if m['enrollment'] > 0])
        
#         return {
#             'success': len(self.conflicts) == 0,
#             'schedule': schedule_data,
#             'conflicts': conflicts_data,
#             'split_modules': split_data,
#             'summary': {
#                 'original_modules': total_original_modules,
#                 'final_modules': total_current_modules,
#                 'scheduled_modules': len(self.schedule),
#                 'conflicts': len(self.conflicts),
#                 'modules_split': len(self.split_modules),
#                 'success_rate': (len(self.schedule) / total_current_modules) * 100 if total_current_modules > 0 else 0
#             }
#         }

# # Flask Routes
# @app.route('/', methods=['GET'])
# def home():
#     """Simple home page"""
#     return jsonify({
#         "message": "Enhanced Intelligent Timetable Scheduler API with Conflict Recommendations",
#         "version": "2.0.0",
#         "endpoints": {
#             "POST /schedule": "Create intelligent schedule with recommendations",
#             "POST /validate": "Validate schedule data structure",
#             "GET /health": "Health check"
#         },
#         "features": [
#             "Automatic module splitting for capacity issues",
#             "Intelligent conflict analysis",
#             "Actionable recommendations for resolving conflicts",
#             "Alternative teacher suggestions",
#             "Optimal time slot recommendations"
#         ]
#     })

# @app.route('/health', methods=['GET'])
# def health_check():
#     """Health check endpoint"""
#     return jsonify({"status": "healthy"})

# @app.route('/schedule', methods=['POST'])
# def create_schedule():
#     """Create intelligent timetable schedule with conflict recommendations"""
#     try:
#         # Get JSON data from request
#         data = request.get_json()
        
#         if not data:
#             return jsonify({"error": "No JSON data provided"}), 400
        
#         # Validate basic structure
#         required_keys = ['schedule_parameters', 'rooms', 'teachers', 'modules']
#         for key in required_keys:
#             if key not in data:
#                 return jsonify({"error": f"Missing required field: {key}"}), 400
        
#         # Create scheduler and run
#         scheduler = IntelligentTimetableScheduler(data)
#         success = scheduler.create_intelligent_schedule()
        
#         # Get results with recommendations
#         results = scheduler.export_results()
        
#         # Return results with appropriate status code
#         status_code = 200 if success else 206  # 206 = Partial Content
#         return jsonify(results), status_code
        
#     except Exception as e:
#         return jsonify({
#             "error": "Processing failed",
#             "message": str(e)
#         }), 500

# @app.route('/validate', methods=['POST'])
# def validate_data():
#     """Validate schedule data structure"""
#     try:
#         data = request.get_json()
        
#         if not data:
#             return jsonify({"error": "No JSON data provided"}), 400
        
#         errors = []
#         warnings = []
        
#         # Check required fields
#         required_keys = ['schedule_parameters', 'rooms', 'teachers', 'modules']
#         for key in required_keys:
#             if key not in data:
#                 errors.append(f"Missing required field: {key}")
        
#         if errors:
#             return jsonify({
#                 "valid": False,
#                 "errors": errors
#             }), 400
        
#         # Check for potential issues
#         if not data.get('rooms'):
#             errors.append("No rooms provided")
        
#         if not data.get('teachers'):
#             errors.append("No teachers provided")
        
#         if not data.get('modules'):
#             warnings.append("No modules provided")
        
#         # Check for oversized modules
#         if data.get('rooms') and data.get('modules'):
#             max_theoretical = max([r['capacity'] for r in data['rooms'] if r.get('type') == 'theoretical'], default=0)
#             max_lab = max([r['capacity'] for r in data['rooms'] if r.get('type') == 'lab'], default=0)
            
#             oversized = []
#             for module in data['modules']:
#                 if module.get('enrollment', 0) == 0:
#                     continue
#                 max_cap = max_theoretical if module.get('branch_type') == 'theoretical' else max_lab
#                 if module.get('enrollment', 0) > max_cap:
#                     oversized.append(module['module_name'])
            
#             if oversized:
#                 warnings.append(f"These modules will be auto-split: {', '.join(oversized)}")
        
#         return jsonify({
#             "valid": len(errors) == 0,
#             "errors": errors,
#             "warnings": warnings
#         })
        
#     except Exception as e:
#         return jsonify({
#             "error": "Validation failed",
#             "message": str(e)
#         }), 500

# if __name__ == '__main__':
#     app.run(debug=True, host='0.0.0.0', port=5000)



#!/usr/bin/env python3
"""
Enhanced Flask API for Intelligent Timetable Scheduler with Dynamic Module Splitting
==================================================================================
Only splits modules when there are room capacity constraints and splitting resolves conflicts
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict
import copy

app = Flask(__name__)
CORS(app)

@dataclass
class Recommendation:
    type: str
    priority: str
    action: str
    details: str
    alternatives: List[str]

@dataclass
class ScheduleSlot:
    day: str
    time: str
    room_id: str
    room_name: str
    module_id: str
    module_name: str
    teacher_id: str
    teacher_name: str
    doctor_id: str
    doctor_name: str
    enrollment: int
    branch_type: str
    is_split_module: bool = False
    original_module_id: str = None

@dataclass
class Conflict:
    type: str
    description: str
    module_id: str
    day: str = None
    time: str = None
    details: dict = None
    recommendations: List[Recommendation] = None

class IntelligentTimetableScheduler:
    def __init__(self, data_dict):
        """Initialize scheduler with data"""
        self.data = copy.deepcopy(data_dict)
        
        self.days = self.data['schedule_parameters']['days']
        self.time_slots = list(set(self.data['schedule_parameters']['time_slots']))
        self.time_slots.sort()
        
        # Processing options
        self.options = self.data.get('processing_options', {
            'enable_auto_splitting': True,
            'enable_conflict_resolution': True,
            'enable_recommendations': True,
            'max_split_branches': 4,
            'min_branch_size': 10,
        })
        
        # Create lookup dictionaries
        self.rooms = {room['room_id']: room for room in self.data['rooms']}
        self.teachers = {teacher['teacher_id']: teacher for teacher in self.data['teachers']}
        self.modules = {module['module_id']: module for module in self.data['modules']}
        
        # Initialize schedule and tracking
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        self.split_modules = []
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)
        
        # Cache for optimization
        self.room_capacity_cache = {}
        self.teacher_availability_cache = {}

    def get_room_capacity_by_type(self, room_type: str) -> dict:
        """Get room capacity statistics by type"""
        if room_type in self.room_capacity_cache:
            return self.room_capacity_cache[room_type]
        
        suitable_rooms = [r for r in self.data['rooms'] if r['type'] == room_type]
        if not suitable_rooms:
            result = {'max': 0, 'available_rooms': [], 'total_capacity': 0}
        else:
            result = {
                'max': max(r['capacity'] for r in suitable_rooms),
                'available_rooms': suitable_rooms,
                'total_capacity': sum(r['capacity'] for r in suitable_rooms)
            }
        
        self.room_capacity_cache[room_type] = result
        return result

    def determine_module_branch_type(self, module: dict) -> Tuple[List[dict], List[dict]]:
        """Determine theoretical and practical components of a module"""
        theoretical_modules = []
        practical_modules = []
        
        # Check if module needs both theoretical and practical components
        has_practical = module.get('has_practical', False) or module.get('practical_sessions_per_theoretical', 0) > 0
        
        # Create theoretical component
        theoretical_module = copy.deepcopy(module)
        theoretical_module['branch_type'] = 'theoretical'
        theoretical_module['module_id'] = f"{module['module_id']}_T"
        theoretical_module['module_name'] = f"{module['module_name']}_T"
        theoretical_modules.append(theoretical_module)
        
        # Create practical component if needed
        if has_practical:
            practical_module = copy.deepcopy(module)
            practical_module['branch_type'] = 'practical'
            practical_module['module_id'] = f"{module['module_id']}_P"
            practical_module['module_name'] = f"{module['module_name']}_P"
            practical_modules.append(practical_module)
        
        return theoretical_modules, practical_modules

    def can_module_be_scheduled_without_splitting(self, module: dict) -> bool:
        """Check if module can be scheduled without splitting"""
        # Get room requirements
        room_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
        room_info = self.get_room_capacity_by_type(room_type)
        
        # Check if any room can accommodate the module
        if module['enrollment'] <= room_info['max']:
            # Check if teacher has availability
            teacher_available_slots = self.get_teacher_available_slots(module['teacher_id'])
            if teacher_available_slots:
                # Check if we can find a slot
                for day, time in teacher_available_slots:
                    suitable_rooms = [r for r in room_info['available_rooms'] 
                                    if r['capacity'] >= module['enrollment']]
                    available_rooms = [r for r in suitable_rooms 
                                     if (day, time) not in self.room_schedule[r['room_id']]]
                    if available_rooms:
                        return True
        
        return False

    def should_split_module(self, module: dict) -> Tuple[bool, str]:
        """Determine if module should be split and why"""
        if not self.options.get('enable_auto_splitting', True):
            return False, "Auto-splitting disabled"
        
        if module['enrollment'] == 0:
            return False, "No enrollment"
        
        if module['enrollment'] < self.options.get('min_branch_size', 10):
            return False, f"Enrollment too small ({module['enrollment']} < {self.options.get('min_branch_size', 10)})"
        
        # Check if module can be scheduled without splitting
        if self.can_module_be_scheduled_without_splitting(module):
            return False, "Can be scheduled without splitting"
        
        # Check room capacity constraints
        room_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
        room_info = self.get_room_capacity_by_type(room_type)
        
        if module['enrollment'] > room_info['max']:
            return True, f"Enrollment ({module['enrollment']}) exceeds max room capacity ({room_info['max']})"
        
        # Check if all suitable rooms are occupied during teacher's available times
        teacher_available_slots = self.get_teacher_available_slots(module['teacher_id'])
        if not teacher_available_slots:
            return False, "Teacher has no availability"
        
        available_slots_with_rooms = 0
        for day, time in teacher_available_slots:
            suitable_rooms = [r for r in room_info['available_rooms'] 
                            if r['capacity'] >= module['enrollment']]
            available_rooms = [r for r in suitable_rooms 
                             if (day, time) not in self.room_schedule[r['room_id']]]
            if available_rooms:
                available_slots_with_rooms += 1
        
        if available_slots_with_rooms == 0:
            # Check if splitting would help by using smaller rooms
            smaller_rooms = [r for r in room_info['available_rooms'] 
                           if r['capacity'] < module['enrollment']]
            if smaller_rooms:
                min_split_size = math.ceil(module['enrollment'] / self.options.get('max_split_branches', 4))
                suitable_small_rooms = [r for r in smaller_rooms if r['capacity'] >= min_split_size]
                if suitable_small_rooms:
                    return True, "All large rooms occupied, but smaller rooms available for split sections"
        
        return False, "No splitting needed"

    def intelligent_split_module(self, module: dict) -> List[dict]:
        """Intelligently split module based on available room capacity and constraints"""
        should_split, reason = self.should_split_module(module)
        
        if not should_split:
            print(f"Not splitting {module['module_name']}: {reason}")
            return [module]
        
        print(f"Splitting {module['module_name']}: {reason}")
        
        room_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
        room_info = self.get_room_capacity_by_type(room_type)
        
        # Calculate optimal split based on available room capacities
        available_capacities = sorted([r['capacity'] for r in room_info['available_rooms']], reverse=True)
        max_branches = min(self.options.get('max_split_branches', 4), len(available_capacities))
        
        # Try different split strategies
        best_split = self.find_optimal_split_strategy(module, available_capacities, max_branches)
        
        if not best_split:
            # Fallback to simple split
            num_branches = math.ceil(module['enrollment'] / room_info['max']) if room_info['max'] > 0 else 2
            num_branches = min(num_branches, max_branches)
            best_split = self.create_equal_split(module, num_branches)
        
        # Record split information
        self.split_modules.append({
            'original': module,
            'split_modules': best_split,
            'reason': reason,
            'strategy': 'intelligent_split'
        })
        
        return best_split

    def find_optimal_split_strategy(self, module: dict, available_capacities: List[int], max_branches: int) -> Optional[List[dict]]:
        """Find optimal way to split module based on available room capacities"""
        enrollment = module['enrollment']
        min_branch_size = self.options.get('min_branch_size', 10)
        
        # Try to use largest available rooms efficiently
        for num_branches in range(2, max_branches + 1):
            avg_size = enrollment / num_branches
            
            if avg_size < min_branch_size:
                continue
            
            # Check if we have enough suitable rooms
            suitable_rooms = [cap for cap in available_capacities if cap >= avg_size]
            if len(suitable_rooms) >= num_branches:
                return self.create_capacity_based_split(module, available_capacities[:num_branches])
        
        return None

    def create_capacity_based_split(self, module: dict, target_capacities: List[int]) -> List[dict]:
        """Create split modules based on target room capacities"""
        split_modules = []
        remaining_enrollment = module['enrollment']
        
        # Calculate splits based on proportional capacity
        total_capacity = sum(target_capacities)
        
        for i, capacity in enumerate(target_capacities):
            if i == len(target_capacities) - 1:
                # Last branch gets remaining students
                branch_enrollment = remaining_enrollment
            else:
                # Proportional split
                proportion = capacity / total_capacity
                branch_enrollment = min(capacity, math.ceil(module['enrollment'] * proportion))
                remaining_enrollment -= branch_enrollment
            
            if branch_enrollment <= 0:
                continue
            
            # Create branch
            branch = copy.deepcopy(module)
            branch_id = f"C{i+1}"
            branch['module_id'] = f"{module['module_id']}_{branch_id}"
            branch['module_name'] = f"{module['module_name']}_{branch_id}"
            branch['enrollment'] = branch_enrollment
            branch['is_split'] = True
            branch['original_module_id'] = module['module_id']
            branch['split_index'] = i + 1
            branch['target_capacity'] = capacity
            
            split_modules.append(branch)
        
        return split_modules

    def create_equal_split(self, module: dict, num_branches: int) -> List[dict]:
        """Create equal-sized split modules"""
        split_modules = []
        students_per_branch = math.ceil(module['enrollment'] / num_branches)
        
        for i in range(num_branches):
            remaining = module['enrollment'] - i * students_per_branch
            if remaining <= 0:
                break
            
            branch_enrollment = min(students_per_branch, remaining)
            
            branch = copy.deepcopy(module)
            branch_id = f"C{i+1}"
            branch['module_id'] = f"{module['module_id']}_{branch_id}"
            branch['module_name'] = f"{module['module_name']}_{branch_id}"
            branch['enrollment'] = branch_enrollment
            branch['is_split'] = True
            branch['original_module_id'] = module['module_id']
            branch['split_index'] = i + 1
            
            split_modules.append(branch)
        
        return split_modules

    def get_teacher_available_slots(self, teacher_id: str) -> List[Tuple[str, str]]:
        """Get available time slots for teacher"""
        if teacher_id in self.teacher_availability_cache:
            available = self.teacher_availability_cache[teacher_id]
        else:
            available = []
            teacher = self.teachers.get(teacher_id)
            if teacher:
                for day in self.days:
                    for time in self.time_slots:
                        if teacher.get('availability', {}).get(day, {}).get(time, False):
                            available.append((day, time))
            self.teacher_availability_cache[teacher_id] = available
        
        # Filter out already scheduled slots
        return [(day, time) for day, time in available 
                if (day, time) not in self.teacher_schedule[teacher_id]]

    def is_room_suitable(self, room_id: str, module: dict) -> bool:
        """Check if room is suitable for module"""
        room = self.rooms.get(room_id)
        if not room:
            return False
        
        if room['capacity'] < module['enrollment']:
            return False
        
        required_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
        return room['type'] == required_type

    def find_available_slot(self, module: dict) -> Optional[Tuple[str, str, str]]:
        """Find available (day, time, room) slot for module"""
        teacher_id = module['teacher_id']
        available_slots = self.get_teacher_available_slots(teacher_id)
        
        # Sort slots by preference (e.g., earlier times first)
        available_slots.sort()
        
        for day, time in available_slots:
            # Find suitable rooms for this time slot
            suitable_rooms = []
            for room_id, room in self.rooms.items():
                if (self.is_room_suitable(room_id, module) and 
                    (day, time) not in self.room_schedule[room_id]):
                    suitable_rooms.append((room_id, room))
            
            # Prefer rooms with capacity closer to enrollment (avoid waste)
            if suitable_rooms:
                suitable_rooms.sort(key=lambda x: abs(x[1]['capacity'] - module['enrollment']))
                return day, time, suitable_rooms[0][0]
        
        return None

    def schedule_module(self, module: dict) -> bool:
        """Attempt to schedule a single module"""
        if module['enrollment'] == 0:
            return True
        
        slot = self.find_available_slot(module)
        if not slot:
            return False
        
        day, time, room_id = slot
        room = self.rooms[room_id]
        
        # Create schedule entry
        schedule_slot = ScheduleSlot(
            day=day,
            time=time,
            room_id=room_id,
            room_name=room['room_name'],
            module_id=module['module_id'],
            module_name=module['module_name'],
            teacher_id=module['teacher_id'],
            teacher_name=module['teacher_name'],
            doctor_id=module['doctor_id'],
            doctor_name=module['doctor_name'],
            enrollment=module['enrollment'],
            branch_type=module['branch_type'],
            is_split_module=module.get('is_split', False),
            original_module_id=module.get('original_module_id')
        )
        
        self.schedule.append(schedule_slot)
        self.scheduled_modules.add(module['module_id'])
        
        # Update tracking
        self.teacher_schedule[module['teacher_id']].add((day, time))
        self.room_schedule[room_id].add((day, time))
        
        return True

    def analyze_scheduling_conflict(self, module: dict) -> List[Recommendation]:
        """Analyze why module couldn't be scheduled"""
        recommendations = []
        
        # Check different conflict types
        teacher_slots = self.get_teacher_available_slots(module['teacher_id'])
        room_type = 'lab' if module['branch_type'] == 'practical' else 'theoretical'
        room_info = self.get_room_capacity_by_type(room_type)
        
        if not teacher_slots:
            recommendations.append(Recommendation(
                type="teacher_availability",
                priority="high",
                action=f"Increase availability for {module['teacher_name']}",
                details="Teacher has no available time slots",
                alternatives=[
                    "Add more available hours for this teacher",
                    "Assign module to different teacher",
                    "Reduce other commitments for this teacher"
                ]
            ))
        
        if module['enrollment'] > room_info['max']:
            recommendations.append(Recommendation(
                type="room_capacity",
                priority="high",
                action="Split module or add larger rooms",
                details=f"Enrollment ({module['enrollment']}) exceeds largest room ({room_info['max']})",
                alternatives=[
                    f"Automatically split into {math.ceil(module['enrollment'] / room_info['max'])} sections",
                    f"Add {room_type} rooms with capacity ≥ {module['enrollment']}",
                    "Consider hybrid/online delivery"
                ]
            ))
        
        return recommendations

    def process_modules_intelligently(self):
        """Process all modules with intelligent splitting"""
        processed_modules = []
        
        for module in self.data['modules']:
            if module['enrollment'] == 0:
                continue
            
            # Determine theoretical and practical components
            theoretical_mods, practical_mods = self.determine_module_branch_type(module)
            
            # Process each component with intelligent splitting
            for mod_list in [theoretical_mods, practical_mods]:
                for mod in mod_list:
                    split_modules = self.intelligent_split_module(mod)
                    processed_modules.extend(split_modules)
        
        return processed_modules

    def create_intelligent_schedule(self) -> bool:
        """Create schedule with intelligent processing"""
        # Process modules with intelligent splitting
        processed_modules = self.process_modules_intelligently()
        
        # Reset scheduling state
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)
        
        # Sort by priority (most constrained first)
        processed_modules.sort(key=lambda x: (
            -x.get('priority', 0),
            len(self.get_teacher_available_slots(x['teacher_id'])),
            -x['enrollment']
        ))
        
        # Schedule modules
        failed_modules = []
        for module in processed_modules:
            if not self.schedule_module(module):
                failed_modules.append(module)
        
        # Analyze conflicts for failed modules
        for module in failed_modules:
            recommendations = self.analyze_scheduling_conflict(module)
            conflict = Conflict(
                type="scheduling_conflict",
                description=f"Cannot schedule {module['module_name']}",
                module_id=module['module_id'],
                details={
                    'teacher_name': module['teacher_name'],
                    'enrollment': module['enrollment'],
                    'branch_type': module['branch_type'],
                    'is_split': module.get('is_split', False)
                },
                recommendations=recommendations
            )
            self.conflicts.append(conflict)
        
        return len(self.conflicts) == 0

    def export_results(self) -> dict:
        """Export complete results"""
        # Convert schedule to dict
        schedule_data = []
        for slot in self.schedule:
            schedule_data.append({
                'day': slot.day,
                'time': slot.time,
                'room_id': slot.room_id,
                'room_name': slot.room_name,
                'module_id': slot.module_id,
                'module_name': slot.module_name,
                'teacher_id': slot.teacher_id,
                'teacher_name': slot.teacher_name,
                'doctor_id': slot.doctor_id,
                'doctor_name': slot.doctor_name,
                'enrollment': slot.enrollment,
                'branch_type': slot.branch_type,
                'is_split_module': slot.is_split_module,
                'original_module_id': slot.original_module_id
            })
        
        # Convert conflicts to dict
        conflicts_data = []
        for conflict in self.conflicts:
            recommendations_data = []
            if conflict.recommendations:
                for rec in conflict.recommendations:
                    recommendations_data.append({
                        'type': rec.type,
                        'priority': rec.priority,
                        'action': rec.action,
                        'details': rec.details,
                        'alternatives': rec.alternatives
                    })
            
            conflicts_data.append({
                'type': conflict.type,
                'description': conflict.description,
                'module_id': conflict.module_id,
                'day': conflict.day,
                'time': conflict.time,
                'details': conflict.details,
                'recommendations': recommendations_data
            })
        
        # Convert split info to dict
        split_data = []
        for info in self.split_modules:
            split_data.append({
                'original_module': {
                    'module_id': info['original']['module_id'],
                    'module_name': info['original']['module_name'],
                    'enrollment': info['original']['enrollment']
                },
                'split_branches': [
                    {
                        'module_id': mod['module_id'],
                        'module_name': mod['module_name'],
                        'enrollment': mod['enrollment']
                    } for mod in info['split_modules']
                ],
                'reason': info['reason'],
                'strategy': info['strategy']
            })
        
        total_modules = len([m for m in self.data['modules'] if m['enrollment'] > 0])
        
        return {
            'success': len(self.conflicts) == 0,
            'schedule': schedule_data,
            'conflicts': conflicts_data,
            'split_modules': split_data,
            'summary': {
                'original_modules': total_modules,
                'final_modules': len(schedule_data) + len(conflicts_data),
                'scheduled_modules': len(schedule_data),
                'conflicts': len(conflicts_data),
                'modules_split': len(split_data),
                'success_rate': (len(schedule_data) / (len(schedule_data) + len(conflicts_data))) * 100 if (len(schedule_data) + len(conflicts_data)) > 0 else 0
            }
        }

# Flask Routes
@app.route('/', methods=['GET'])
def home():
    """API documentation"""
    return jsonify({
        "message": "Enhanced Intelligent Timetable Scheduler API v2.1",
        "features": [
            "Dynamic module splitting only when necessary",
            "Room capacity constraint resolution",
            "Intelligent conflict analysis with recommendations",
            "Theoretical and practical component handling",
            "Teacher availability optimization"
        ],
        "endpoints": {
            "POST /schedule": "Create intelligent schedule",
            "POST /validate": "Validate input data",
            "GET /health": "Health check"
        }
    })

@app.route('/health', methods=['GET'])
def health_check():
    """Health check"""
    return jsonify({"status": "healthy"})

@app.route('/schedule', methods=['POST'])
def create_schedule():
    """Create intelligent timetable schedule"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
        
        # Validate structure
        required_keys = ['schedule_parameters', 'rooms', 'teachers', 'modules']
        for key in required_keys:
            if key not in data:
                return jsonify({"error": f"Missing required field: {key}"}), 400
        
        # Create scheduler and run
        scheduler = IntelligentTimetableScheduler(data)
        success = scheduler.create_intelligent_schedule()
        
        # Get results
        results = scheduler.export_results()
        
        status_code = 200 if success else 206
        return jsonify(results), status_code
        
    except Exception as e:
        return jsonify({
            "error": "Processing failed",
            "message": str(e)
        }), 500

@app.route('/validate', methods=['POST'])
def validate_data():
    """Validate input data structure"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
        
        errors = []
        warnings = []
        
        # Check required fields
        required_keys = ['schedule_parameters', 'rooms', 'teachers', 'modules']
        for key in required_keys:
            if key not in data:
                errors.append(f"Missing required field: {key}")
        
        if not errors:
            # Check for potential issues
            if not data.get('rooms'):
                errors.append("No rooms provided")
            
            if not data.get('teachers'):
                errors.append("No teachers provided")
            
            # Check room capacity issues
            if data.get('rooms') and data.get('modules'):
                theoretical_rooms = [r for r in data['rooms'] if r.get('type') == 'theoretical']
                lab_rooms = [r for r in data['rooms'] if r.get('type') == 'lab']
                
                max_theoretical = max([r['capacity'] for r in theoretical_rooms]) if theoretical_rooms else 0
                max_lab = max([r['capacity'] for r in lab_rooms]) if lab_rooms else 0
                
                large_modules = []
                for module in data['modules']:
                    enrollment = module.get('enrollment', 0)
                    if enrollment == 0:
                        continue
                    
                    # Estimate required capacity
                    if module.get('has_practical', False):
                        if enrollment > max_lab:
                            large_modules.append(f"{module['module_name']} (practical: {enrollment} > {max_lab})")
                    if enrollment > max_theoretical:
                        large_modules.append(f"{module['module_name']} (theoretical: {enrollment} > {max_theoretical})")
                
                if large_modules:
                    warnings.append(f"These modules may be auto-split: {', '.join(large_modules[:3])}")
        
        return jsonify({
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        })
        
    except Exception as e:
        return jsonify({
            "error": "Validation failed",
            "message": str(e)
        }), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
    