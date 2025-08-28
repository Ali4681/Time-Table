#!/usr/bin/env python3
"""
🎯 COMPREHENSIVE TIMETABLE DEVELOPMENT & TESTING SOLVER 🎯

Features:
- Intelligent module splitting based on room availability
- Multiple solutions with conflict level grouping
- Comprehensive constraint handling
- Development and testing focused API
- Detailed analytics and reporting

Author: AI Assistant
Version: 1.0.0
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from ortools.sat.python import cp_model
import time
import math
import json
from collections import defaultdict
from datetime import datetime
import traceback

app = Flask(__name__)
CORS(app)

# ============================================================================
# CORE DATA STRUCTURES
# ============================================================================

class TimetableConfig:
    """Configuration constants for the timetable solver"""
    
    # Room capacity thresholds for intelligent splitting
    LARGE_HALL_MIN_CAPACITY = 100
    MEDIUM_HALL_MIN_CAPACITY = 50
    SMALL_HALL_MIN_CAPACITY = 20
    
    # Default capacities when splitting is needed
    DEFAULT_THEORETICAL_CAPACITY = 60
    DEFAULT_PRACTICAL_CAPACITY = 25
    
    # Solver configuration
    MAX_SOLVE_TIME_SECONDS = 90
    MAX_CONFLICT_LEVELS = 15
    
    # Solution quality thresholds
    EXCELLENT_SCHEDULING_RATE = 0.95
    GOOD_SCHEDULING_RATE = 0.80
    ACCEPTABLE_SCHEDULING_RATE = 0.60

class TimetableSolution:
    """Represents a complete timetable solution with metadata"""
    
    def __init__(self, assignments, conflicts, unscheduled, metadata):
        self.assignments = assignments
        self.conflicts = conflicts
        self.unscheduled = unscheduled
        self.metadata = metadata
        
        # Calculate derived metrics
        self.conflict_count = len(conflicts)
        self.scheduled_count = len(assignments)
        self.total_sessions = self.scheduled_count + len(unscheduled)
        self.scheduling_rate = self.scheduled_count / max(self.total_sessions, 1)
        self.quality_score = self._calculate_quality_score()
    
    def _calculate_quality_score(self):
        """Calculate a quality score from 0-100"""
        base_score = self.scheduling_rate * 100
        conflict_penalty = min(self.conflict_count * 5, 50)
        return max(0, base_score - conflict_penalty)
    
    def to_dict(self):
        """Convert solution to dictionary format"""
        return {
            "assignments": self.assignments,
            "conflicts": self.conflicts,
            "unscheduled": self.unscheduled,
            "metadata": self.metadata,
            "stats": {
                "conflict_count": self.conflict_count,
                "scheduled_count": self.scheduled_count,
                "total_sessions": self.total_sessions,
                "scheduling_rate": round(self.scheduling_rate, 3),
                "quality_score": round(self.quality_score, 2)
            }
        }

# ============================================================================
# INTELLIGENT MODULE SPLITTING ENGINE
# ============================================================================

class IntelligentModuleSplitter:
    """Handles intelligent module splitting based on room availability and constraints"""
    
    def __init__(self, rooms, students, config=None):
        self.rooms = rooms
        self.students = students
        self.config = config or TimetableConfig()
        
        # Analyze available room capacities
        self.room_analysis = self._analyze_rooms()
        
    def _analyze_rooms(self):
        """Analyze available rooms and their capacities"""
        theoretical_rooms = [r for r in self.rooms if r["type"] in ["theoretical", "lecture_hall"]]
        practical_rooms = [r for r in self.rooms if r["type"] in ["lab", "practical"]]
        
        theoretical_capacities = sorted([r["capacity"] for r in theoretical_rooms], reverse=True)
        practical_capacities = sorted([r["capacity"] for r in practical_rooms], reverse=True)
        
        return {
            "theoretical_rooms": theoretical_rooms,
            "practical_rooms": practical_rooms,
            "theoretical_capacities": theoretical_capacities,
            "practical_capacities": practical_capacities,
            "max_theoretical": max(theoretical_capacities) if theoretical_capacities else 0,
            "max_practical": max(practical_capacities) if practical_capacities else 0,
            "total_theoretical_slots": len(theoretical_rooms),
            "total_practical_slots": len(practical_rooms)
        }
    
    def split_modules_intelligently(self, modules):
        """
        Split modules intelligently based on enrollment and available room capacities
        """
        print("🔧 Starting intelligent module splitting...")
        
        split_modules = []
        splitting_report = {
            "modules_split": [],
            "total_original": len(modules),
            "total_final": 0,
            "splitting_strategy": "intelligent_capacity_based",
            "room_utilization_optimization": True
        }
        
        for module in modules:
            module_split_result = self._split_single_module(module)
            split_modules.extend(module_split_result["branches"])
            
            if len(module_split_result["branches"]) > 1:
                splitting_report["modules_split"].append({
                    "original_module": module["module_id"],
                    "original_enrollment": module.get("enrollment", 0),
                    "branches_created": len(module_split_result["branches"]),
                    "split_reason": module_split_result["split_reason"],
                    "branches": [
                        {
                            "branch_id": branch["module_id"],
                            "type": branch.get("branch_type", "original"),
                            "enrollment": branch.get("enrollment", 0),
                            "target_capacity": branch.get("target_room_capacity", 0)
                        }
                        for branch in module_split_result["branches"]
                    ]
                })
        
        splitting_report["total_final"] = len(split_modules)
        
        # Update student enrollments
        updated_students = self._update_student_enrollments(split_modules, splitting_report)
        
        print(f"✅ Intelligent splitting complete: {len(modules)} → {len(split_modules)} modules")
        return split_modules, updated_students, splitting_report
    
    def _split_single_module(self, module):
        """Split a single module based on enrollment and room availability"""
        module_id = module["module_id"]
        enrollment = self._calculate_module_enrollment(module)
        
        theoretical_sessions = module.get("theoretical_sessions", 0)
        practical_sessions = module.get("practical_sessions_per_theoretical", 0)
        
        branches = []
        split_reason = "no_split_needed"
        
        # Determine splitting strategy
        if theoretical_sessions > 0:
            theoretical_strategy = self._determine_splitting_strategy(
                enrollment, self.room_analysis["theoretical_capacities"], "theoretical"
            )
            
            if theoretical_strategy["needs_splitting"]:
                split_reason = theoretical_strategy["reason"]
                branches.extend(self._create_theoretical_branches(
                    module, enrollment, theoretical_strategy
                ))
            else:
                # No splitting needed for theoretical
                theoretical_branch = module.copy()
                theoretical_branch["enrollment"] = enrollment
                theoretical_branch["branch_type"] = "theoretical"
                theoretical_branch["target_room_capacity"] = theoretical_strategy["target_capacity"]
                branches.append(theoretical_branch)
        
        if practical_sessions > 0:
            practical_strategy = self._determine_splitting_strategy(
                enrollment, self.room_analysis["practical_capacities"], "practical"
            )
            
            if practical_strategy["needs_splitting"]:
                if split_reason == "no_split_needed":
                    split_reason = practical_strategy["reason"]
                branches.extend(self._create_practical_branches(
                    module, enrollment, practical_strategy
                ))
            else:
                # No splitting needed for practical
                practical_branch = module.copy()
                practical_branch["enrollment"] = enrollment
                practical_branch["branch_type"] = "practical"
                practical_branch["theoretical_sessions"] = 0
                practical_branch["target_room_capacity"] = practical_strategy["target_capacity"]
                branches.append(practical_branch)
        
        # If no sessions at all, keep original
        if not branches:
            branches = [module.copy()]
            
        return {
            "branches": branches,
            "split_reason": split_reason
        }
    
    def _determine_splitting_strategy(self, enrollment, available_capacities, session_type):
        """Determine the optimal splitting strategy for given enrollment and room type"""
        if not available_capacities:
            return {
                "needs_splitting": False,
                "reason": f"no_{session_type}_rooms_available",
                "target_capacity": 0,
                "branches_needed": 0
            }
        
        # Find the smallest room that can accommodate all students
        suitable_rooms = [cap for cap in available_capacities if cap >= enrollment]
        
        if suitable_rooms:
            # Perfect fit - no splitting needed
            return {
                "needs_splitting": False,
                "reason": "fits_in_single_room",
                "target_capacity": min(suitable_rooms),
                "branches_needed": 1
            }
        else:
            # Need to split - use largest available rooms
            max_capacity = max(available_capacities)
            branches_needed = math.ceil(enrollment / max_capacity)
            
            return {
                "needs_splitting": True,
                "reason": f"enrollment_exceeds_largest_{session_type}_room",
                "target_capacity": max_capacity,
                "branches_needed": branches_needed
            }
    
    def _create_theoretical_branches(self, module, total_enrollment, strategy):
        """Create theoretical branches based on splitting strategy"""
        branches = []
        capacity_per_branch = strategy["target_capacity"]
        branches_needed = strategy["branches_needed"]
        
        for i in range(branches_needed):
            start_idx = i * capacity_per_branch
            end_idx = min((i + 1) * capacity_per_branch, total_enrollment)
            branch_enrollment = end_idx - start_idx
            
            branch = module.copy()
            branch["module_id"] = f"{module['module_id']}_T{i+1}"
            branch["module_name"] = f"{module.get('module_name', module['module_id'])}_T{i+1}"
            branch["enrollment"] = branch_enrollment
            branch["practical_sessions_per_theoretical"] = 0  # Only theoretical
            branch["branch_type"] = "theoretical"
            branch["branch_index"] = i + 1
            branch["parent_module"] = module["module_id"]
            branch["target_room_capacity"] = capacity_per_branch
            
            branches.append(branch)
        
        return branches
    
    def _create_practical_branches(self, module, total_enrollment, strategy):
        """Create practical branches based on splitting strategy"""
        branches = []
        capacity_per_branch = strategy["target_capacity"]
        branches_needed = strategy["branches_needed"]
        
        for i in range(branches_needed):
            start_idx = i * capacity_per_branch
            end_idx = min((i + 1) * capacity_per_branch, total_enrollment)
            branch_enrollment = end_idx - start_idx
            
            branch = module.copy()
            branch["module_id"] = f"{module['module_id']}_P{i+1}"
            branch["module_name"] = f"{module.get('module_name', module['module_id'])}_P{i+1}"
            branch["enrollment"] = branch_enrollment
            branch["theoretical_sessions"] = 0  # Only practical
            branch["branch_type"] = "practical"
            branch["branch_index"] = i + 1
            branch["parent_module"] = module["module_id"]
            branch["target_room_capacity"] = capacity_per_branch
            
            branches.append(branch)
        
        return branches
    
    def _calculate_module_enrollment(self, module):
        """Calculate actual enrollment for a module"""
        module_name = module.get("module_name", module["module_id"])
        
        # Count students enrolled in this module
        enrolled_count = sum(
            1 for student in self.students
            if module_name in student.get("enrolled_modules", [])
        )
        
        # Use provided enrollment if higher (accounts for students not in current data)
        return max(enrolled_count, module.get("enrollment", 0))
    
    def _update_student_enrollments(self, split_modules, splitting_report):
        """Update student enrollments to match split modules"""
        updated_students = []
        
        # Create mapping from original modules to their branches
        module_branch_mapping = {}
        for split_detail in splitting_report["modules_split"]:
            original_module = split_detail["original_module"]
            branches = [branch["branch_id"] for branch in split_detail["branches"]]
            module_branch_mapping[original_module] = branches
        
        for student in self.students:
            updated_student = student.copy()
            new_enrolled_modules = []
            
            for module_name in student.get("enrolled_modules", []):
                if module_name in module_branch_mapping:
                    # Module was split - assign student to appropriate branches
                    branches = module_branch_mapping[module_name]
                    # For simplicity, assign to first branch (could be more sophisticated)
                    new_enrolled_modules.extend(branches)
                else:
                    # Module wasn't split - keep original
                    new_enrolled_modules.append(module_name)
            
            updated_student["enrolled_modules"] = new_enrolled_modules
            updated_students.append(updated_student)
        
        return updated_students

# ============================================================================
# MULTI-SOLUTION CSP ENGINE
# ============================================================================

class MultiSolutionCSPSolver:
    """CSP solver that generates multiple solutions with different conflict levels"""
    
    def __init__(self, config=None):
        self.config = config or TimetableConfig()
    
    def solve_multiple_solutions(self, input_data):
        """
        Generate multiple timetable solutions with different conflict levels
        """
        print("🚀 Starting multi-solution CSP solving...")
        
        start_time = time.time()
        
        # Prepare data structures
        days, slots, rooms, teachers, students, modules, sessions = self._prepare_data_structures(input_data)
        
        # Generate solutions with increasing conflict tolerance
        solutions_by_conflict_level = {}
        
        for max_conflicts in range(0, self.config.MAX_CONFLICT_LEVELS + 1):
            print(f"🔍 Solving with max {max_conflicts} conflicts...")
            
            solution = self._solve_with_conflict_limit(
                days, slots, rooms, teachers, students, modules, sessions, max_conflicts
            )
            
            if solution:
                conflict_level = solution.conflict_count
                if conflict_level not in solutions_by_conflict_level:
                    solutions_by_conflict_level[conflict_level] = []
                solutions_by_conflict_level[conflict_level].append(solution)
                
                print(f"✅ Found solution with {conflict_level} conflicts")
                
                # Stop if we found a perfect solution
                if conflict_level == 0:
                    break
            else:
                print(f"❌ No solution with {max_conflicts} max conflicts")
        
        total_time = time.time() - start_time
        
        return self._format_results(solutions_by_conflict_level, input_data, total_time)
    
    def _prepare_data_structures(self, input_data):
        """Prepare and validate data structures for solving"""
        
        # Extract basic parameters
        schedule_params = input_data["schedule_parameters"]
        days = schedule_params["days"]
        slots = schedule_params["time_slots"]
        
        # Process rooms
        rooms = []
        for i, room_data in enumerate(input_data["rooms"]):
            room = {
                "index": i,
                "id": room_data.get("room_id", room_data.get("id")),
                "name": room_data.get("room_name", room_data.get("name", "")),
                "capacity": room_data["capacity"],
                "type": room_data["type"]
            }
            rooms.append(room)
        
        # Process teachers
        teachers = {}
        for i, teacher_data in enumerate(input_data["teachers"]):
            teacher_id = teacher_data["teacher_id"]
            teachers[teacher_id] = {
                "index": i,
                "id": teacher_id,
                "name": teacher_data.get("teacher_name", teacher_data.get("name", teacher_id)),
                "availability": teacher_data.get("availability", {})
            }
        
        # Process students
        students = {}
        for i, student_data in enumerate(input_data["students"]):
            student_id = student_data["student_id"]
            students[student_id] = {
                "index": i,
                "id": student_id,
                "name": student_data.get("student_name", student_id),
                "year_group": student_data["year_group"],
                "enrolled_modules": student_data.get("enrolled_modules", [])
            }
        
        # Process modules
        modules = {}
        for module_data in input_data["modules"]:
            module_id = module_data["module_id"]
            modules[module_id] = {
                "id": module_id,
                "name": module_data.get("module_name", module_id),
                "teacher_id": module_data.get("teacher_id"),
                "year_groups": module_data.get("year_groups", []),
                "theoretical_sessions": module_data.get("theoretical_sessions", 0),
                "practical_sessions_per_theoretical": module_data.get("practical_sessions_per_theoretical", 0),
                "enrollment": module_data.get("enrollment", 0),
                "branch_type": module_data.get("branch_type"),
                "target_room_capacity": module_data.get("target_room_capacity", 0)
            }
        
        # Generate sessions
        sessions = self._generate_sessions(modules, students, rooms)
        
        return days, slots, rooms, teachers, students, modules, sessions
    
    def _generate_sessions(self, modules, students, rooms):
        """Generate sessions from modules"""
        sessions = []
        session_id = 0
        
        for module_id, module in modules.items():
            # Find students enrolled in this module
            enrolled_students = [
                student_id for student_id, student in students.items()
                if module_id in student["enrolled_modules"]
            ]
            
            if not enrolled_students:
                continue
            
            # Find compatible rooms based on enrollment and type
            def find_compatible_rooms(session_type, student_count):
                compatible = []
                required_types = {
                    "theoretical": ["theoretical", "lecture_hall"],
                    "practical": ["lab", "practical"]
                }
                
                for room in rooms:
                    if (room["type"] in required_types.get(session_type, []) and 
                        room["capacity"] >= student_count):
                        compatible.append(room["index"])
                
                return compatible
            
            # Generate theoretical sessions
            for i in range(module["theoretical_sessions"]):
                compatible_rooms = find_compatible_rooms("theoretical", len(enrolled_students))
                
                session = {
                    "id": session_id,
                    "session_name": f"{module_id}_T{i+1}",
                    "module_id": module_id,
                    "teacher_id": module["teacher_id"],
                    "students": enrolled_students,
                    "type": "theoretical",
                    "compatible_rooms": compatible_rooms
                }
                sessions.append(session)
                session_id += 1
            
            # Generate practical sessions
            for i in range(module["practical_sessions_per_theoretical"]):
                compatible_rooms = find_compatible_rooms("practical", len(enrolled_students))
                
                session = {
                    "id": session_id,
                    "session_name": f"{module_id}_P{i+1}",
                    "module_id": module_id,
                    "teacher_id": module["teacher_id"],
                    "students": enrolled_students,
                    "type": "practical",
                    "compatible_rooms": compatible_rooms
                }
                sessions.append(session)
                session_id += 1
        
        return sessions
    
    def _solve_with_conflict_limit(self, days, slots, rooms, teachers, students, modules, sessions, max_conflicts):
        """Solve with a specific conflict limit"""
        
        n_days = len(days)
        n_slots = len(slots)
        n_rooms = len(rooms)
        n_time_slots = n_days * n_slots
        n_sessions = len(sessions)
        
        # Create CP model
        model = cp_model.CpModel()
        
        # Decision variables
        session_vars = {}
        conflict_vars = {}
        
        # Session assignment variables
        for i, session in enumerate(sessions):
            if session["compatible_rooms"]:
                # Room assignment
                session_vars[i] = {
                    "room": model.NewIntVar(0, n_rooms - 1, f"room_{i}"),
                    "time": model.NewIntVar(0, n_time_slots - 1, f"time_{i}"),
                    "scheduled": model.NewBoolVar(f"scheduled_{i}")
                }
                
                # Restrict to compatible rooms
                model.AddAllowedAssignments([session_vars[i]["room"]], 
                                          [(r,) for r in session["compatible_rooms"]])
            else:
                # No compatible rooms
                session_vars[i] = {
                    "scheduled": model.NewBoolVar(f"scheduled_{i}")
                }
                model.Add(session_vars[i]["scheduled"] == 0)
        
        # Conflict tracking variables
        conflict_id = 0
        
        # Room conflicts
        for i in range(n_sessions):
            for j in range(i + 1, n_sessions):
                if (i in session_vars and "room" in session_vars[i] and 
                    j in session_vars and "room" in session_vars[j]):
                    
                    conflict_var = model.NewBoolVar(f"room_conflict_{conflict_id}")
                    conflict_vars[conflict_id] = {
                        "type": "room",
                        "sessions": [i, j],
                        "var": conflict_var
                    }
                    
                    # Conflict logic
                    same_room = model.NewBoolVar(f"same_room_{conflict_id}")
                    same_time = model.NewBoolVar(f"same_time_{conflict_id}")
                    both_scheduled = model.NewBoolVar(f"both_scheduled_{conflict_id}")
                    
                    model.Add(session_vars[i]["room"] == session_vars[j]["room"]).OnlyEnforceIf(same_room)
                    model.Add(session_vars[i]["room"] != session_vars[j]["room"]).OnlyEnforceIf(same_room.Not())
                    
                    model.Add(session_vars[i]["time"] == session_vars[j]["time"]).OnlyEnforceIf(same_time)
                    model.Add(session_vars[i]["time"] != session_vars[j]["time"]).OnlyEnforceIf(same_time.Not())
                    
                    model.AddBoolAnd([session_vars[i]["scheduled"], session_vars[j]["scheduled"]]).OnlyEnforceIf(both_scheduled)
                    
                    model.AddBoolAnd([same_room, same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                    model.AddBoolOr([same_room.Not(), same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                    
                    conflict_id += 1
        
        # Teacher conflicts  
        teacher_sessions = defaultdict(list)
        for i, session in enumerate(sessions):
            if session["teacher_id"]:
                teacher_sessions[session["teacher_id"]].append(i)
        
        for teacher_id, session_indices in teacher_sessions.items():
            for i in range(len(session_indices)):
                for j in range(i + 1, len(session_indices)):
                    sess_i, sess_j = session_indices[i], session_indices[j]
                    
                    if (sess_i in session_vars and "time" in session_vars[sess_i] and
                        sess_j in session_vars and "time" in session_vars[sess_j]):
                        
                        conflict_var = model.NewBoolVar(f"teacher_conflict_{conflict_id}")
                        conflict_vars[conflict_id] = {
                            "type": "teacher",
                            "teacher": teacher_id,
                            "sessions": [sess_i, sess_j],
                            "var": conflict_var
                        }
                        
                        same_time = model.NewBoolVar(f"teacher_same_time_{conflict_id}")
                        both_scheduled = model.NewBoolVar(f"teacher_both_scheduled_{conflict_id}")
                        
                        model.Add(session_vars[sess_i]["time"] == session_vars[sess_j]["time"]).OnlyEnforceIf(same_time)
                        model.Add(session_vars[sess_i]["time"] != session_vars[sess_j]["time"]).OnlyEnforceIf(same_time.Not())
                        
                        model.AddBoolAnd([session_vars[sess_i]["scheduled"], session_vars[sess_j]["scheduled"]]).OnlyEnforceIf(both_scheduled)
                        
                        model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                        model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                        
                        conflict_id += 1
        
        # Student conflicts
        student_sessions = defaultdict(list)
        for i, session in enumerate(sessions):
            for student_id in session["students"]:
                student_sessions[student_id].append(i)
        
        for student_id, session_indices in student_sessions.items():
            for i in range(len(session_indices)):
                for j in range(i + 1, len(session_indices)):
                    sess_i, sess_j = session_indices[i], session_indices[j]
                    
                    if (sess_i in session_vars and "time" in session_vars[sess_i] and
                        sess_j in session_vars and "time" in session_vars[sess_j]):
                        
                        conflict_var = model.NewBoolVar(f"student_conflict_{conflict_id}")
                        conflict_vars[conflict_id] = {
                            "type": "student",
                            "student": student_id,
                            "sessions": [sess_i, sess_j],
                            "var": conflict_var
                        }
                        
                        same_time = model.NewBoolVar(f"student_same_time_{conflict_id}")
                        both_scheduled = model.NewBoolVar(f"student_both_scheduled_{conflict_id}")
                        
                        model.Add(session_vars[sess_i]["time"] == session_vars[sess_j]["time"]).OnlyEnforceIf(same_time)
                        model.Add(session_vars[sess_i]["time"] != session_vars[sess_j]["time"]).OnlyEnforceIf(same_time.Not())
                        
                        model.AddBoolAnd([session_vars[sess_i]["scheduled"], session_vars[sess_j]["scheduled"]]).OnlyEnforceIf(both_scheduled)
                        
                        model.AddBoolAnd([same_time, both_scheduled]).OnlyEnforceIf(conflict_var)
                        model.AddBoolOr([same_time.Not(), both_scheduled.Not()]).OnlyEnforceIf(conflict_var.Not())
                        
                        conflict_id += 1
        
        # Constraint: limit total conflicts
        if conflict_vars:
            total_conflicts = model.NewIntVar(0, len(conflict_vars), "total_conflicts")
            model.Add(total_conflicts == sum(conflict_data["var"] for conflict_data in conflict_vars.values()))
            model.Add(total_conflicts <= max_conflicts)
        
        # Objective: maximize scheduled sessions, minimize conflicts
        total_scheduled = model.NewIntVar(0, n_sessions, "total_scheduled")
        model.Add(total_scheduled == sum(session_vars[i]["scheduled"] for i in session_vars))
        
        if conflict_vars:
            objective = model.NewIntVar(-len(conflict_vars) * 1000, n_sessions * 1000, "objective")
            model.Add(objective == total_scheduled * 1000 - sum(conflict_data["var"] for conflict_data in conflict_vars.values()) * 10)
            model.Maximize(objective)
        else:
            model.Maximize(total_scheduled)
        
        # Solve
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.config.MAX_SOLVE_TIME_SECONDS / self.config.MAX_CONFLICT_LEVELS
        
        status = solver.Solve(model)
        
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            return self._extract_solution(solver, session_vars, conflict_vars, sessions, days, slots, rooms)
        
        return None
    
    def _extract_solution(self, solver, session_vars, conflict_vars, sessions, days, slots, rooms):
        """Extract solution from solved model"""
        assignments = []
        conflicts = []
        unscheduled = []
        
        n_slots = len(slots)
        
        # Extract assignments
        for i, session in enumerate(sessions):
            if i in session_vars and solver.Value(session_vars[i]["scheduled"]):
                if "room" in session_vars[i] and "time" in session_vars[i]:
                    room_idx = solver.Value(session_vars[i]["room"])
                    time_slot = solver.Value(session_vars[i]["time"])
                    
                    day_idx = time_slot // n_slots
                    slot_idx = time_slot % n_slots
                    
                    assignment = {
                        "session_id": session["session_name"],
                        "module_id": session["module_id"],
                        "room_id": rooms[room_idx]["id"],
                        "room_name": rooms[room_idx]["name"],
                        "room_capacity": rooms[room_idx]["capacity"],
                        "day": days[day_idx],
                        "time_slot": slots[slot_idx],
                        "teacher_id": session["teacher_id"],
                        "students": session["students"],
                        "student_count": len(session["students"]),
                        "type": session["type"]
                    }
                    assignments.append(assignment)
                else:
                    unscheduled.append({
                        "session_id": session["session_name"],
                        "module_id": session["module_id"],
                        "reason": "no_compatible_rooms"
                    })
            else:
                unscheduled.append({
                    "session_id": session["session_name"],
                    "module_id": session["module_id"],
                    "reason": "could_not_schedule"
                })
        
        # Extract conflicts
        for conflict_id, conflict_data in conflict_vars.items():
            if solver.Value(conflict_data["var"]):
                conflict_info = {
                    "type": conflict_data["type"],
                    "sessions": [sessions[i]["session_name"] for i in conflict_data["sessions"]],
                    "modules": [sessions[i]["module_id"] for i in conflict_data["sessions"]]
                }
                
                if conflict_data["type"] == "teacher":
                    conflict_info["teacher_id"] = conflict_data["teacher"]
                elif conflict_data["type"] == "student":
                    conflict_info["student_id"] = conflict_data["student"]
                
                conflicts.append(conflict_info)
        
        metadata = {
            "solver_status": "optimal" if solver.ObjectiveValue() is not None else "feasible",
            "solve_time": solver.WallTime(),
            "objective_value": solver.ObjectiveValue() if solver.ObjectiveValue() is not None else 0
        }
        
        return TimetableSolution(assignments, conflicts, unscheduled, metadata)
    
    def _format_results(self, solutions_by_conflict_level, input_data, total_time):
        """Format final results"""
        
        # Sort conflict levels
        sorted_conflict_levels = sorted(solutions_by_conflict_level.keys())
        
        # Prepare grouped solutions
        grouped_solutions = {}
        all_solutions = []
        
        for conflict_level in sorted_conflict_levels:
            solutions = solutions_by_conflict_level[conflict_level]
            grouped_solutions[conflict_level] = [sol.to_dict() for sol in solutions]
            all_solutions.extend(solutions)
        
        # Find best solution
        best_solution = max(all_solutions, key=lambda x: x.quality_score) if all_solutions else None
        
        # Calculate statistics
        total_sessions = best_solution.total_sessions if best_solution else 0
        
        result = {
            "status": "success" if all_solutions else "no_solutions",
            "total_solutions_found": len(all_solutions),
            "conflict_levels_available": sorted_conflict_levels,
            "solutions_by_conflict_level": grouped_solutions,
            "best_solution": best_solution.to_dict() if best_solution else None,
            "summary": {
                "total_sessions": total_sessions,
                "max_scheduled": max([sol.scheduled_count for sol in all_solutions]) if all_solutions else 0,
                "min_conflicts": min([sol.conflict_count for sol in all_solutions]) if all_solutions else 0,
                "best_quality_score": best_solution.quality_score if best_solution else 0
            },
            "execution_stats": {
                "total_runtime_ms": int(total_time * 1000),
                "avg_solve_time_per_level": int((total_time / max(len(sorted_conflict_levels), 1)) * 1000)
            },
            "input_analysis": self._analyze_input(input_data),
            "timestamp": datetime.now().isoformat()
        }
        
        return result
    
    def _analyze_input(self, input_data):
        """Analyze input data and provide insights"""
        rooms = input_data["rooms"]
        teachers = input_data["teachers"]
        students = input_data["students"] 
        modules = input_data["modules"]
        
        total_sessions = sum(
            m.get("theoretical_sessions", 0) + m.get("practical_sessions_per_theoretical", 0)
            for m in modules
        )
        
        schedule_params = input_data["schedule_parameters"]
        total_time_slots = len(schedule_params["days"]) * len(schedule_params["time_slots"])
        total_room_slots = len(rooms) * total_time_slots
        
        return {
            "total_rooms": len(rooms),
            "total_teachers": len(teachers),
            "total_students": len(students),
            "total_modules": len(modules),
            "total_sessions_needed": total_sessions,
            "total_time_slots": total_time_slots,
            "total_room_slots": total_room_slots,
            "capacity_utilization": min(100, (total_sessions / max(total_room_slots, 1)) * 100),
            "problem_complexity": "High" if total_sessions > total_room_slots * 0.8 else "Medium" if total_sessions > total_room_slots * 0.5 else "Low"
        }

# ============================================================================
# FLASK API ENDPOINTS
# ============================================================================

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "timetable-dev-solver",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    })

@app.route('/solve-intelligent', methods=['POST'])
def solve_intelligent():
    """
    Main endpoint for intelligent timetable solving with module splitting
    """
    try:
        print("🎯 Starting intelligent timetable solving...")
        start_time = time.time()
        
        # Get input data
        input_data = request.get_json()
        if not input_data:
            return jsonify({
                "status": "error",
                "message": "No input data provided"
            }), 400
        
        # Validate required fields
        required_fields = ["schedule_parameters", "rooms", "teachers", "students", "modules"]
        for field in required_fields:
            if field not in input_data:
                return jsonify({
                    "status": "error",
                    "message": f"Missing required field: {field}"
                }), 400
        
        # Initialize intelligent module splitter
        splitter = IntelligentModuleSplitter(
            input_data["rooms"], 
            input_data["students"]
        )
        
        # Split modules intelligently
        split_modules, updated_students, splitting_report = splitter.split_modules_intelligently(
            input_data["modules"]
        )
        
        # Update input data with split modules and updated students
        processed_input = input_data.copy()
        processed_input["modules"] = split_modules
        processed_input["students"] = updated_students
        
        # Initialize multi-solution solver
        solver = MultiSolutionCSPSolver()
        
        # Solve for multiple solutions
        results = solver.solve_multiple_solutions(processed_input)
        
        # Add splitting information to results
        results["module_splitting"] = splitting_report
        results["processing_time_ms"] = int((time.time() - start_time) * 1000)
        
        print(f"✅ Intelligent solving complete in {results['processing_time_ms']}ms")
        
        return jsonify(results)
        
    except Exception as e:
        print(f"❌ Error in intelligent solving: {str(e)}")
        traceback.print_exc()
        
        return jsonify({
            "status": "error",
            "message": f"Internal error: {str(e)}",
            "error_type": type(e).__name__
        }), 500

@app.route('/analyze-input', methods=['POST'])
def analyze_input():
    """
    Analyze input data and suggest optimal splitting strategy
    """
    try:
        input_data = request.get_json()
        if not input_data:
            return jsonify({
                "status": "error",
                "message": "No input data provided"
            }), 400
        
        # Initialize splitter for analysis
        splitter = IntelligentModuleSplitter(
            input_data["rooms"],
            input_data["students"]
        )
        
        analysis = {
            "room_analysis": splitter.room_analysis,
            "module_analysis": [],
            "recommendations": [],
            "estimated_complexity": "Low"
        }
        
        # Analyze each module
        for module in input_data["modules"]:
            enrollment = splitter._calculate_module_enrollment(module)
            
            theoretical_strategy = splitter._determine_splitting_strategy(
                enrollment, splitter.room_analysis["theoretical_capacities"], "theoretical"
            ) if module.get("theoretical_sessions", 0) > 0 else None
            
            practical_strategy = splitter._determine_splitting_strategy(
                enrollment, splitter.room_analysis["practical_capacities"], "practical"
            ) if module.get("practical_sessions_per_theoretical", 0) > 0 else None
            
            module_analysis = {
                "module_id": module["module_id"],
                "enrollment": enrollment,
                "theoretical_sessions": module.get("theoretical_sessions", 0),
                "practical_sessions": module.get("practical_sessions_per_theoretical", 0),
                "theoretical_strategy": theoretical_strategy,
                "practical_strategy": practical_strategy,
                "splitting_needed": (
                    (theoretical_strategy and theoretical_strategy["needs_splitting"]) or
                    (practical_strategy and practical_strategy["needs_splitting"])
                )
            }
            
            analysis["module_analysis"].append(module_analysis)
        
        # Generate recommendations
        modules_needing_split = [m for m in analysis["module_analysis"] if m["splitting_needed"]]
        if modules_needing_split:
            analysis["recommendations"].append(
                f"{len(modules_needing_split)} modules will be automatically split to fit available rooms"
            )
            analysis["estimated_complexity"] = "High" if len(modules_needing_split) > 3 else "Medium"
        
        return jsonify({
            "status": "success",
            "analysis": analysis
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Analysis failed: {str(e)}"
        }), 500

@app.route('/test-splitting', methods=['POST'])
def test_splitting():
    """
    Test module splitting without full solving
    """
    try:
        input_data = request.get_json()
        if not input_data:
            return jsonify({
                "status": "error",
                "message": "No input data provided"
            }), 400
        
        # Initialize splitter
        splitter = IntelligentModuleSplitter(
            input_data["rooms"],
            input_data["students"]
        )
        
        # Test splitting
        split_modules, updated_students, splitting_report = splitter.split_modules_intelligently(
            input_data["modules"]
        )
        
        return jsonify({
            "status": "success",
            "original_modules": len(input_data["modules"]),
            "final_modules": len(split_modules),
            "splitting_report": splitting_report,
            "sample_split_modules": split_modules[:5],  # Show first 5 for preview
            "updated_student_count": len(updated_students)
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Splitting test failed: {str(e)}"
        }), 500

if __name__ == '__main__':
    print("🎯 ============ TIMETABLE DEV SOLVER STARTING ============ 🎯")
    print("🚀 Features:")
    print("   • Intelligent module splitting based on room availability")
    print("   • Multiple solutions with conflict level grouping")
    print("   • Comprehensive constraint handling")
    print("   • Development and testing focused")
    print("📊 Endpoints:")
    print("   • POST /solve-intelligent    - Main solving endpoint")
    print("   • POST /analyze-input        - Input analysis and recommendations")
    print("   • POST /test-splitting       - Test module splitting")
    print("   • GET  /health               - Health check")
    print("🌐 Starting server on http://localhost:5001...")
    print("=" * 70)
    
    app.run(host='0.0.0.0', port=5001, debug=True)