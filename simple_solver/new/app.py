"""
Enhanced Multi-Solution University Timetable Solver
==================================================

Tries multiple strategies to achieve 100% scheduling success
Returns ranked solutions with detailed diagnostics
Helps users identify and fix constraint bottlenecks
"""

import json
import math
from collections import defaultdict, Counter
from typing import Dict, List, Tuple, Optional
import itertools
import copy

class EnhancedUniversityScheduler:
    """Enhanced scheduler that tries multiple approaches for optimal results"""
    
    def __init__(self):
        self.debug_mode = True
        
    def solve_timetable(self, input_data: dict) -> dict:
        """
        Main solving method - tries multiple strategies to find best solutions
        """
        
        try:
            # 1. Prepare data
            data = self._prepare_data(input_data)
            
            # 2. Handle module splitting
            data = self._handle_module_splitting(data)
            
            # 3. Generate sessions
            sessions = self._generate_sessions(data)
            
            # 4. Analyze constraints and bottlenecks
            constraint_analysis = self._analyze_constraints(data, sessions)
            
            # 5. Try multiple scheduling strategies
            solutions = self._try_multiple_strategies(sessions, data)
            
            # 6. Rank and return solutions with diagnostics
            return self._format_multi_solution_results(solutions, constraint_analysis, data, sessions)
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__
            }
    
    def _prepare_data(self, input_data: dict) -> dict:
        """Validate and prepare data"""
        
        required_keys = ["schedule_parameters", "rooms", "teachers", "students", "modules"]
        for key in required_keys:
            if key not in input_data:
                raise ValueError(f"Missing required key: {key}")
        
        # Deep copy to avoid modifying original
        data = json.loads(json.dumps(input_data))
        
        # Ensure all students are marked as final year if not specified
        for student in data["students"]:
            if "year_group" not in student:
                student["year_group"] = 5
        
        return data
    
    def _handle_module_splitting(self, data: dict) -> dict:
        """Split modules that exceed room capacity"""
        
        # Find max capacities
        theoretical_rooms = [r for r in data["rooms"] if r["type"] in ["theoretical", "lecture_hall"]]
        lab_rooms = [r for r in data["rooms"] if r["type"] in ["lab", "practical"]]
        
        max_theoretical = max([r["capacity"] for r in theoretical_rooms]) if theoretical_rooms else 100
        max_lab = max([r["capacity"] for r in lab_rooms]) if lab_rooms else 50
        
        new_modules = []
        splitting_report = []
        
        for module in data["modules"]:
            enrollment = module["enrollment"]
            
            # Check if splitting needed
            if enrollment > max_theoretical or enrollment > max_lab:
                # Split the module
                branches = self._split_module(module, max_theoretical, max_lab)
                new_modules.extend(branches)
                
                # Update student enrollments
                self._update_student_enrollments_for_split(data["students"], module["module_id"], branches)
                
                splitting_report.append({
                    "original_module": module["module_id"],
                    "enrollment": enrollment,
                    "branches_created": len(branches)
                })
            else:
                new_modules.append(module)
        
        data["modules"] = new_modules
        data["splitting_report"] = splitting_report
        return data
    
    def _split_module(self, module: dict, max_theoretical: int, max_lab: int) -> List[dict]:
        """Split a module into smaller groups"""
        
        enrollment = module["enrollment"]
        branches = []
        
        # Split theoretical sessions
        if module.get("theoretical_sessions", 0) > 0:
            groups_needed = math.ceil(enrollment / max_theoretical)
            students_per_group = math.ceil(enrollment / groups_needed)
            
            for i in range(groups_needed):
                remaining = enrollment - i * students_per_group
                if remaining <= 0:
                    break
                    
                branch_enrollment = min(students_per_group, remaining)
                
                branch = module.copy()
                branch.update({
                    "module_id": f"{module['module_id']}_C{i+1}",
                    "module_name": f"{module['module_name']} (Group {i+1})",
                    "enrollment": branch_enrollment,
                    "practical_sessions_per_theoretical": 0,
                    "parent_module": module["module_id"],
                    "branch_type": "theoretical",
                    "branch_number": i + 1
                })
                branches.append(branch)
        
        # Split practical sessions
        practical_sessions = module.get("theoretical_sessions", 0) * module.get("practical_sessions_per_theoretical", 0)
        if practical_sessions > 0:
            groups_needed = math.ceil(enrollment / max_lab)
            students_per_group = math.ceil(enrollment / groups_needed)
            
            for i in range(groups_needed):
                remaining = enrollment - i * students_per_group
                if remaining <= 0:
                    break
                    
                branch_enrollment = min(students_per_group, remaining)
                
                branch = module.copy()
                branch.update({
                    "module_id": f"{module['module_id']}_P{i+1}",
                    "module_name": f"{module['module_name']} (Lab {i+1})",
                    "enrollment": branch_enrollment,
                    "theoretical_sessions": 0,
                    "practical_sessions_per_theoretical": 1,
                    "parent_module": module["module_id"],
                    "branch_type": "practical",
                    "branch_number": i + 1
                })
                branches.append(branch)
        
        return branches
    
    def _update_student_enrollments_for_split(self, students: List[dict], original_module_id: str, branches: List[dict]):
        """Update student enrollments when modules are split"""
        
        enrolled_students = [s for s in students if original_module_id in s["enrolled_modules"]]
        if not enrolled_students:
            return
        
        theoretical_branches = [b for b in branches if b.get("branch_type") == "theoretical"]
        practical_branches = [b for b in branches if b.get("branch_type") == "practical"]
        
        for student in enrolled_students:
            # Remove original module
            student["enrolled_modules"] = [m for m in student["enrolled_modules"] if m != original_module_id]
            
            # Add to first available branches
            if theoretical_branches:
                student["enrolled_modules"].append(theoretical_branches[0]["module_id"])
            if practical_branches:
                student["enrolled_modules"].append(practical_branches[0]["module_id"])
    
    def _generate_sessions(self, data: dict) -> List[dict]:
        """Generate all sessions from modules"""
        
        sessions = []
        session_counter = 0
        
        for module in data["modules"]:
            # Get final year students for this module
            final_year_students = [
                s["student_id"] for s in data["students"]
                if module["module_id"] in s["enrolled_modules"]
            ]
            
            # Generate theoretical sessions
            for i in range(module.get("theoretical_sessions", 0)):
                session = {
                    "session_id": f"session_{session_counter}",
                    "module_id": module["module_id"],
                    "module_name": module["module_name"],
                    "teacher_id": module["teacher_id"],
                    "final_year_students": final_year_students,
                    "total_enrollment": module["enrollment"],
                    "type": "theoretical",
                    "session_number": i + 1,
                    "parent_module": module.get("parent_module", module["module_id"]),
                    "branch_type": module.get("branch_type", "original"),
                    "branch_number": module.get("branch_number", 1)
                }
                sessions.append(session)
                session_counter += 1
            
            # Generate practical sessions
            practical_sessions = module.get("theoretical_sessions", 0) * module.get("practical_sessions_per_theoretical", 0)
            for i in range(practical_sessions):
                session = {
                    "session_id": f"session_{session_counter}",
                    "module_id": module["module_id"],
                    "module_name": module["module_name"],
                    "teacher_id": module["teacher_id"],
                    "final_year_students": final_year_students,
                    "total_enrollment": module["enrollment"],
                    "type": "practical",
                    "session_number": i + 1,
                    "parent_module": module.get("parent_module", module["module_id"]),
                    "branch_type": module.get("branch_type", "original"),
                    "branch_number": module.get("branch_number", 1)
                }
                sessions.append(session)
                session_counter += 1
        
        return sessions
    
    def _analyze_constraints(self, data: dict, sessions: List[dict]) -> dict:
        """Analyze constraint bottlenecks that might prevent 100% scheduling"""
        
        analysis = {
            "total_sessions": len(sessions),
            "theoretical_sessions": len([s for s in sessions if s["type"] == "theoretical"]),
            "practical_sessions": len([s for s in sessions if s["type"] == "practical"]),
            "bottlenecks": [],
            "recommendations": []
        }
        
        days = data["schedule_parameters"]["days"]
        time_slots = data["schedule_parameters"]["time_slots"]
        total_time_slots = len(days) * len(time_slots)
        
        # 1. Room capacity analysis
        theoretical_rooms = [r for r in data["rooms"] if r["type"] in ["theoretical", "lecture_hall"]]
        lab_rooms = [r for r in data["rooms"] if r["type"] in ["lab", "practical"]]
        
        theoretical_capacity = sum(r["capacity"] for r in theoretical_rooms) * total_time_slots
        lab_capacity = sum(r["capacity"] for r in lab_rooms) * total_time_slots
        
        theoretical_demand = sum(s["total_enrollment"] for s in sessions if s["type"] == "theoretical")
        practical_demand = sum(s["total_enrollment"] for s in sessions if s["type"] == "practical")
        
        if theoretical_demand > theoretical_capacity:
            analysis["bottlenecks"].append({
                "type": "room_capacity",
                "category": "theoretical",
                "demand": theoretical_demand,
                "capacity": theoretical_capacity,
                "deficit": theoretical_demand - theoretical_capacity
            })
            analysis["recommendations"].append("Add more theoretical rooms or increase capacity")
        
        if practical_demand > lab_capacity:
            analysis["bottlenecks"].append({
                "type": "room_capacity", 
                "category": "practical",
                "demand": practical_demand,
                "capacity": lab_capacity,
                "deficit": practical_demand - lab_capacity
            })
            analysis["recommendations"].append("Add more lab rooms or increase capacity")
        
        # 2. Teacher availability analysis
        teacher_sessions = defaultdict(list)
        for session in sessions:
            teacher_sessions[session["teacher_id"]].append(session)
        
        for teacher_id, teacher_session_list in teacher_sessions.items():
            teacher = next(t for t in data["teachers"] if t["teacher_id"] == teacher_id)
            
            # Count available slots for this teacher
            available_slots = 0
            for day in days:
                for time_slot in time_slots:
                    if self._is_teacher_available(teacher_id, day, time_slot, data):
                        available_slots += 1
            
            required_slots = len(teacher_session_list)
            
            if required_slots > available_slots:
                analysis["bottlenecks"].append({
                    "type": "teacher_availability",
                    "teacher_id": teacher_id,
                    "teacher_name": teacher.get("teacher_name", "Unknown"),
                    "required_slots": required_slots,
                    "available_slots": available_slots,
                    "deficit": required_slots - available_slots
                })
                analysis["recommendations"].append(f"Increase availability for teacher {teacher.get('teacher_name', teacher_id)}")
        
        # 3. Time slot density analysis
        if analysis["total_sessions"] > total_time_slots:
            analysis["bottlenecks"].append({
                "type": "time_slot_shortage",
                "total_sessions": analysis["total_sessions"],
                "total_time_slots": total_time_slots,
                "deficit": analysis["total_sessions"] - total_time_slots
            })
            analysis["recommendations"].append("Add more time slots or reduce number of sessions")
        
        return analysis
    
    def _try_multiple_strategies(self, sessions: List[dict], data: dict) -> List[dict]:
        """Try multiple scheduling strategies and return all solutions"""
        
        strategies = [
            ("Priority_FinalYear", self._strategy_priority_final_year),
            ("Priority_Enrollment", self._strategy_priority_enrollment),
            ("Priority_Teacher_Load", self._strategy_priority_teacher_load),
            ("Priority_Room_Type", self._strategy_priority_room_type),
            ("Backtrack_Simple", self._strategy_backtrack_simple),
            ("Load_Balance", self._strategy_load_balance)
        ]
        
        solutions = []
        
        for strategy_name, strategy_func in strategies:
            try:
                # Create fresh copy of sessions for each strategy
                sessions_copy = json.loads(json.dumps(sessions))
                
                # Apply strategy
                assignments, unscheduled = strategy_func(sessions_copy, data)
                
                # Validate solution
                conflicts = self._validate_solution(assignments)
                
                # Calculate stats
                stats = {
                    "total_sessions": len(sessions),
                    "scheduled_count": len(assignments),
                    "unscheduled_count": len(unscheduled),
                    "conflict_count": len(conflicts),
                    "scheduling_rate": len(assignments) / len(sessions) if sessions else 0,
                    "quality_score": self._calculate_quality_score(assignments, conflicts)
                }
                
                solution = {
                    "strategy": strategy_name,
                    "assignments": assignments,
                    "unscheduled": unscheduled,
                    "conflicts": conflicts,
                    "stats": stats,
                    "is_optimal": stats["scheduling_rate"] == 1.0 and stats["conflict_count"] == 0
                }
                
                solutions.append(solution)
                
                # If we found optimal solution, try to find more optimal solutions
                if solution["is_optimal"]:
                    if self.debug_mode:
                        print(f"✅ OPTIMAL SOLUTION FOUND: {strategy_name}")
                
            except Exception as e:
                if self.debug_mode:
                    print(f"❌ Strategy {strategy_name} failed: {str(e)}")
                continue
        
        # Sort solutions by quality (optimal first, then by scheduling rate)
        solutions.sort(key=lambda x: (-int(x["is_optimal"]), -x["stats"]["scheduling_rate"], x["stats"]["conflict_count"]))
        
        return solutions
    
    def _strategy_priority_final_year(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 1: Prioritize by final year student count"""
        
        def priority_key(session):
            return (
                -len(session["final_year_students"]),
                -session["total_enrollment"],
                session["type"] == "practical"
            )
        
        sessions = sorted(sessions, key=priority_key)
        return self._schedule_sessions_greedy(sessions, data)
    
    def _strategy_priority_enrollment(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 2: Prioritize by total enrollment"""
        
        def priority_key(session):
            return (
                -session["total_enrollment"],
                -len(session["final_year_students"]),
                session["type"] == "practical"
            )
        
        sessions = sorted(sessions, key=priority_key)
        return self._schedule_sessions_greedy(sessions, data)
    
    def _strategy_priority_teacher_load(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 3: Prioritize by teacher load (teachers with more sessions first)"""
        
        teacher_session_counts = Counter(session["teacher_id"] for session in sessions)
        
        def priority_key(session):
            return (
                -teacher_session_counts[session["teacher_id"]],
                -len(session["final_year_students"]),
                session["type"] == "practical"
            )
        
        sessions = sorted(sessions, key=priority_key)
        return self._schedule_sessions_greedy(sessions, data)
    
    def _strategy_priority_room_type(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 4: Prioritize practical sessions first (harder to schedule)"""
        
        def priority_key(session):
            return (
                session["type"] == "theoretical",  # Practical first
                -len(session["final_year_students"]),
                -session["total_enrollment"]
            )
        
        sessions = sorted(sessions, key=priority_key)
        return self._schedule_sessions_greedy(sessions, data)
    
    def _strategy_backtrack_simple(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 5: Simple backtracking when greedy fails"""
        
        # Start with greedy
        assignments, unscheduled = self._strategy_priority_final_year(sessions, data)
        
        # If some sessions unscheduled, try backtracking
        if unscheduled:
            # Try rearranging last few assignments
            backtrack_attempts = min(5, len(assignments))
            
            for attempt in range(backtrack_attempts):
                # Remove last assignment
                if assignments:
                    removed = assignments.pop()
                    unscheduled.insert(0, {
                        "session_id": removed["session_id"],
                        "module_id": removed["module_id"],
                        "reason": "Backtracked for optimization"
                    })
                    
                    # Try to reschedule all unscheduled
                    new_assignments, still_unscheduled = self._try_reschedule(unscheduled, assignments, data)
                    
                    if len(still_unscheduled) < len(unscheduled):
                        # Improvement found
                        assignments.extend(new_assignments)
                        unscheduled = still_unscheduled
                    else:
                        # No improvement, restore
                        assignments.append(removed)
                        unscheduled.pop(0)
                        break
        
        return assignments, unscheduled
    
    def _strategy_load_balance(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Strategy 6: Balance load across teachers and time slots"""
        
        # Start with teacher load balancing
        teacher_loads = defaultdict(int)
        
        def priority_key(session):
            teacher_load = teacher_loads[session["teacher_id"]]
            teacher_loads[session["teacher_id"]] += 1
            
            return (
                teacher_load,  # Balance load
                -len(session["final_year_students"]),
                session["type"] == "practical"
            )
        
        sessions = sorted(sessions, key=priority_key)
        return self._schedule_sessions_greedy(sessions, data)
    
    def _schedule_sessions_greedy(self, sessions: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Standard greedy scheduling algorithm"""
        
        days = data["schedule_parameters"]["days"]
        time_slots = data["schedule_parameters"]["time_slots"]
        rooms = data["rooms"]
        
        assignments = []
        unscheduled = []
        
        # Initialize tracking
        schedule = {}
        final_year_student_schedule = defaultdict(list)
        teacher_schedule = defaultdict(list)
        
        for session in sessions:
            scheduled = False
            
            # Try to find a valid slot for this session
            for day in days:
                if scheduled:
                    break
                    
                for time_slot in time_slots:
                    if scheduled:
                        break
                    
                    time_key = (day, time_slot)
                    
                    # Check if teacher is available
                    if not self._is_teacher_available(session["teacher_id"], day, time_slot, data):
                        continue
                    
                    # Check for teacher conflicts
                    if time_key in teacher_schedule[session["teacher_id"]]:
                        continue
                    
                    # Check for final year student conflicts
                    if self._has_final_year_student_conflict(session, time_key, final_year_student_schedule):
                        continue
                    
                    # Find a compatible room
                    room = self._find_compatible_room(session, time_key, rooms, schedule)
                    if room is None:
                        continue
                    
                    # SUCCESS - Schedule this session
                    assignment = {
                        "session_id": session["session_id"],
                        "module_id": session["module_id"],
                        "module_name": session["module_name"],
                        "original_module_id": session["parent_module"],
                        "room_id": room["room_id"],
                        "room_name": room["room_name"],
                        "day": day,
                        "time_slot": time_slot,
                        "teacher_id": session["teacher_id"],
                        "students": session["final_year_students"],
                        "student_count": len(session["final_year_students"]),
                        "total_enrollment": session["total_enrollment"],
                        "type": session["type"],
                        "is_split_branch": session["parent_module"] != session["module_id"],
                        "branch_type": session["branch_type"],
                        "branch_number": session["branch_number"]
                    }
                    
                    assignments.append(assignment)
                    
                    # Update tracking
                    if time_key not in schedule:
                        schedule[time_key] = {}
                    schedule[time_key][room["room_id"]] = session
                    
                    teacher_schedule[session["teacher_id"]].append(time_key)
                    
                    for student_id in session["final_year_students"]:
                        final_year_student_schedule[student_id].append(time_key)
                    
                    scheduled = True
            
            if not scheduled:
                unscheduled.append({
                    "session_id": session["session_id"],
                    "module_id": session["module_id"],
                    "reason": "No compatible slot found without conflicts"
                })
        
        return assignments, unscheduled
    
    def _try_reschedule(self, unscheduled_sessions: List[dict], existing_assignments: List[dict], data: dict) -> Tuple[List[dict], List[dict]]:
        """Try to reschedule unscheduled sessions"""
        
        # This is a simplified version - could be enhanced with more sophisticated algorithms
        sessions_to_schedule = []
        for uns in unscheduled_sessions:
            # Find original session data
            session_id = uns["session_id"]
            # This would need to be implemented with access to original session data
            pass
        
        # For now, return empty results
        return [], unscheduled_sessions
    
    def _is_teacher_available(self, teacher_id: str, day: str, time_slot: str, data: dict) -> bool:
        """Check if teacher is available at given time"""
        
        teacher = next((t for t in data["teachers"] if t["teacher_id"] == teacher_id), None)
        if not teacher or "availability" not in teacher:
            return True
        
        availability = teacher["availability"]
        if day not in availability:
            return True
        
        if time_slot not in availability[day]:
            return True
        
        return availability[day][time_slot]
    
    def _has_final_year_student_conflict(self, session: dict, time_key: Tuple[str, str], student_schedule: dict) -> bool:
        """Check if any final year student has a conflict at this time"""
        
        for student_id in session["final_year_students"]:
            if time_key in student_schedule[student_id]:
                return True
        
        return False
    
    def _find_compatible_room(self, session: dict, time_key: Tuple[str, str], rooms: List[dict], schedule: dict) -> Optional[dict]:
        """Find a compatible room that's available at this time"""
        
        # Filter rooms by type compatibility
        compatible_rooms = []
        for room in rooms:
            # Check capacity
            if room["capacity"] < session["total_enrollment"]:
                continue
            
            # Check type compatibility
            if session["type"] == "theoretical" and room["type"] not in ["theoretical", "lecture_hall"]:
                continue
            if session["type"] == "practical" and room["type"] not in ["lab", "practical"]:
                continue
            
            compatible_rooms.append(room)
        
        # Check availability
        if time_key not in schedule:
            schedule[time_key] = {}
        
        for room in compatible_rooms:
            if room["room_id"] not in schedule[time_key]:
                return room
        
        return None
    
    def _validate_solution(self, assignments: List[dict]) -> List[dict]:
        """Validate the solution for conflicts"""
        
        conflicts = []
        time_slot_map = defaultdict(list)
        
        # Group by time slot
        for assignment in assignments:
            time_key = f"{assignment['day']}_{assignment['time_slot']}"
            time_slot_map[time_key].append(assignment)
        
        # Check for conflicts in each time slot
        for time_key, slot_assignments in time_slot_map.items():
            # Student conflicts
            student_modules = defaultdict(list)
            for assignment in slot_assignments:
                for student_id in assignment["students"]:
                    student_modules[student_id].append(assignment["module_id"])
            
            for student_id, modules in student_modules.items():
                if len(modules) > 1:
                    conflicts.append({
                        "type": "final_year_student_conflict",
                        "student_id": student_id,
                        "time": time_key,
                        "modules": modules,
                        "severity": "CRITICAL"
                    })
            
            # Teacher conflicts
            teacher_modules = defaultdict(list)
            for assignment in slot_assignments:
                teacher_modules[assignment["teacher_id"]].append(assignment["module_id"])
            
            for teacher_id, modules in teacher_modules.items():
                if len(modules) > 1:
                    conflicts.append({
                        "type": "teacher_conflict",
                        "teacher_id": teacher_id,
                        "time": time_key,
                        "modules": modules,
                        "severity": "MAJOR"
                    })
            
            # Room conflicts
            room_modules = defaultdict(list)
            for assignment in slot_assignments:
                room_modules[assignment["room_id"]].append(assignment["module_id"])
            
            for room_id, modules in room_modules.items():
                if len(modules) > 1:
                    conflicts.append({
                        "type": "room_conflict",
                        "room_id": room_id,
                        "time": time_key,
                        "modules": modules,
                        "severity": "MINOR"
                    })
        
        return conflicts
    
    def _calculate_quality_score(self, assignments: List[dict], conflicts: List[dict]) -> float:
        """Calculate solution quality score"""
        
        if not assignments:
            return 0.0
        
        base_score = 100.0
        
        # Heavy penalty for conflicts
        base_score -= len(conflicts) * 25
        
        return max(0.0, base_score)
    
    def _format_multi_solution_results(self, solutions: List[dict], constraint_analysis: dict, data: dict, sessions: List[dict]) -> dict:
        """Format multiple solutions with diagnostics"""
        
        # Find optimal solutions
        optimal_solutions = [s for s in solutions if s["is_optimal"]]
        suboptimal_solutions = [s for s in solutions if not s["is_optimal"]]
        
        result = {
            "success": True,
            "optimal_solutions_found": len(optimal_solutions),
            "total_solutions_tried": len(solutions),
            "constraint_analysis": constraint_analysis
        }
        
        if optimal_solutions:
            # Return best optimal solution as primary
            result["solution"] = {
                "assignments": optimal_solutions[0]["assignments"],
                "unscheduled": optimal_solutions[0]["unscheduled"],
                "conflicts": optimal_solutions[0]["conflicts"],
                "stats": optimal_solutions[0]["stats"],
                "strategy_used": optimal_solutions[0]["strategy"],
                "splitting_report": data.get("splitting_report", [])
            }
            result["status"] = "OPTIMAL"
            result["message"] = f"🎉 PERFECT SOLUTION FOUND! 100% sessions scheduled with 0 conflicts using {optimal_solutions[0]['strategy']} strategy."
            
            # Include alternative optimal solutions if any
            if len(optimal_solutions) > 1:
                result["alternative_optimal_solutions"] = [
                    {
                        "strategy": sol["strategy"],
                        "stats": sol["stats"]
                    } for sol in optimal_solutions[1:]
                ]
        
        else:
            # No optimal solution found
            best_solution = solutions[0] if solutions else None
            
            if best_solution:
                result["solution"] = {
                    "assignments": best_solution["assignments"],
                    "unscheduled": best_solution["unscheduled"],
                    "conflicts": best_solution["conflicts"],
                    "stats": best_solution["stats"],
                    "strategy_used": best_solution["strategy"],
                    "splitting_report": data.get("splitting_report", [])
                }
                result["status"] = "SUBOPTIMAL"
                result["message"] = f"⚠️  Best solution achieved: {best_solution['stats']['scheduling_rate']:.1%} success rate using {best_solution['strategy']} strategy."
            else:
                result["status"] = "FAILED"
                result["message"] = "❌ No valid solutions found."
        
        # Add all solution comparisons
        result["solution_comparison"] = [
            {
                "strategy": sol["strategy"],
                "scheduling_rate": f"{sol['stats']['scheduling_rate']:.1%}",
                "scheduled": f"{sol['stats']['scheduled_count']}/{sol['stats']['total_sessions']}",
                "conflicts": sol['stats']['conflict_count'],
                "quality_score": f"{sol['stats']['quality_score']:.1f}/100",
                "is_optimal": sol["is_optimal"]
            } for sol in solutions
        ]
        
        # Add recommendations
        result["recommendations"] = constraint_analysis.get("recommendations", [])
        
        # Add detailed bottleneck analysis
        if constraint_analysis.get("bottlenecks"):
            result["bottleneck_analysis"] = constraint_analysis["bottlenecks"]
        
        return result

# Example usage with the same input data
if __name__ == "__main__":
    
    sample_input = {
      "schedule_parameters": {
          "days": [
              "Saturday",
              "Sunday",
              "Monday",
              "Tuesday",
              "Wednesday",
              "Friday"
          ],
          "time_slots": [
              "08:30",
              "10:00",
              "11:45",
              "13:15",
              "10:00",
              "13:15",
              "08:30",
              "11:45",
              "08:30",
              "10:00",
              "11:45",
              "13:15",
              "08:30",
              "10:00",
              "11:45",
              "13:15",
              "08:30",
              "10:00",
              "11:45",
              "13:15",
              "08:30",
              "10:00",
              "11:45",
              "13:15"
          ],
          "practical_sessions_per_theoretical": 1
      },
      "rooms": [
          {
              "room_id": "685715cd37e9224871c4d6d9",
              "room_name": "020",
              "capacity": 50,
              "type": "theoretical"
          },
          {
              "room_id": "685715d937e9224871c4d6dc",
              "room_name": "021",
              "capacity": 40,
              "type": "theoretical"
          },
          {
              "room_id": "685715e137e9224871c4d6df",
              "room_name": "206",
              "capacity": 25,
              "type": "theoretical"
          },
          {
              "room_id": "685715eb37e9224871c4d6e2",
              "room_name": "207",
              "capacity": 50,
              "type": "theoretical"
          },
          {
              "room_id": "685715f837e9224871c4d6e5",
              "room_name": "209",
              "capacity": 25,
              "type": "theoretical"
          },
          {
              "room_id": "6857161437e9224871c4d6e8",
              "room_name": "مخبر 0",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857161d37e9224871c4d6eb",
              "room_name": "مخبر 1",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857164537e9224871c4d6f0",
              "room_name": "مخبر 2",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857165837e9224871c4d6f3",
              "room_name": "مخبر 3",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857166f37e9224871c4d6f6",
              "room_name": "مخبر نظم اتصالات",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857168237e9224871c4d6f9",
              "room_name": "مخبر الالكترونيات",
              "capacity": 20,
              "type": "lab"
          },
          {
              "room_id": "6857264e37e9224871c4dbda",
              "room_name": "مخبر فيزياء",
              "capacity": 20,
              "type": "lab"
          }
      ],
      "teachers": [
          {
              "teacher_id": "6857214337e9224871c4da0d",
              "teacher_name": "Ahmad zeqzq",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857216a37e9224871c4da15",
              "teacher_name": "Mohhamed Kebya",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685ea5fd8bfb5627b500d3af",
              "teacher_name": "aaaaaaaaaaaaaaa",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685498efa5416e17380aecdd",
              "teacher_name": "Abd Alkader Tesqia",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857181b37e9224871c4d73e",
              "teacher_name": "Bader Alden Kasab",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571bc037e9224871c4d81f",
              "teacher_name": "Abdallah taleb",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571c4537e9224871c4d833",
              "teacher_name": "Abd Elkader Jokhadar",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571cbb37e9224871c4d863",
              "teacher_name": "Mahmoud shaar",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "6857203937e9224871c4d99a",
              "teacher_name": "Mohammed Khatib",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857211537e9224871c4d9ec",
              "teacher_name": "Aref Neama",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685725cf37e9224871c4dba4",
              "teacher_name": "Ghefar Alrefay",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571f5c37e9224871c4d95b",
              "teacher_name": "Jamal alshar",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857188a37e9224871c4d752",
              "teacher_name": "Razan fattal",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "68571c9437e9224871c4d84f",
              "teacher_name": "Yaser Estanboli",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571d6837e9224871c4d8b4",
              "teacher_name": "Abd almonaem",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685721af37e9224871c4da1f",
              "teacher_name": "Anas Rukby",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "6857234337e9224871c4da96",
              "teacher_name": "Esraa farran",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685815fb3da098d80cad30bf",
              "teacher_name": "aaaaaaaa",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571b2437e9224871c4d7ea",
              "teacher_name": "Ismail",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857177f37e9224871c4d724",
              "teacher_name": "yahia freed",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "684f4c65b9f6937dcd08aa1b",
              "teacher_name": "Iyad Hilaly",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571b9137e9224871c4d810",
              "teacher_name": "Mohammed Hesno",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "68571de637e9224871c4d8ec",
              "teacher_name": "Fatema",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571cf637e9224871c4d880",
              "teacher_name": "Ayaman Naal",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571d2e37e9224871c4d89e",
              "teacher_name": "Riyad AL Mustafa",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857212637e9224871c4d9fe",
              "teacher_name": "Ola Ibrahim",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685721dd37e9224871c4da2b",
              "teacher_name": "Malak Salouh",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "685721f737e9224871c4da39",
              "teacher_name": "Tahnaa Taleeb",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "6857236137e9224871c4daa2",
              "teacher_name": "Mohhamed Taoela",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685720c637e9224871c4d9c8",
              "teacher_name": "Bassam Othmani",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685724aa37e9224871c4db49",
              "teacher_name": "Reham Mazketly",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857226237e9224871c4da59",
              "teacher_name": "Iman Ktoa",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685725ea37e9224871c4dbb2",
              "teacher_name": "Salma salem",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  }
              }
          },
          {
              "teacher_id": "6857228937e9224871c4da68",
              "teacher_name": "Hazar",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685720af37e9224871c4d9ba",
              "teacher_name": "Basheer Kharrat",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685724cd37e9224871c4db57",
              "teacher_name": "Abd alazez mansour",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571aaa37e9224871c4d7da",
              "teacher_name": "Amera Ibrahim",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857280f37e9224871c4dc09",
              "teacher_name": "Nour Kanaan",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857200137e9224871c4d97f",
              "teacher_name": "Hussen aljassem",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571f8837e9224871c4d96d",
              "teacher_name": "abd albaset haider",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857260437e9224871c4dbc0",
              "teacher_name": "Mohhamed Zedan",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685725b237e9224871c4db90",
              "teacher_name": "Mujahed Jessry",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857241c37e9224871c4daf9",
              "teacher_name": "Raman Murad ",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857245537e9224871c4db19",
              "teacher_name": "Shayar Qaryouz",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "68571efc37e9224871c4d92d",
              "teacher_name": "Samer Khangi",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857248e37e9224871c4db37",
              "teacher_name": "Abeer",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": False,
                      "13:15": False
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857239737e9224871c4dab8",
              "teacher_name": "Sara Karoom",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857199337e9224871c4d777",
              "teacher_name": "Hanadi jadeba",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "685722fd37e9224871c4da76",
              "teacher_name": "Basema Herballi",
              "availability": {
                  "Saturday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Tuesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          },
          {
              "teacher_id": "6857251f37e9224871c4db6c",
              "teacher_name": "Talal Arnos",
              "availability": {
                  "Saturday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Sunday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Monday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  },
                  "Tuesday": {
                      "08:30": True,
                      "10:00": True,
                      "11:45": True,
                      "13:15": True
                  },
                  "Wednesday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": True,
                      "13:15": True
                  },
                  "Friday": {
                      "08:30": False,
                      "10:00": False,
                      "11:45": False,
                      "13:15": False
                  }
              }
          }
      ],
      "students": [
          {
              "student_id": "6854a0518afa612a0e8c379a",
              "year_group": 5,
              "enrolled_modules": [
                  "نظم تفرعية وموزعة_C1",
                  "نظم تفرعية وموزعة_C11",
                  "امن شبكات_C1",
                  "امن شبكات_C11",
                  "امن معلومات_C1",
                  "امن معلومات_C11",
                  "حوسبة مفتوحة المصدر_C1",
                  "حوسبة مفتوحة المصدر_C11",
                  "قواعد معطيات متقدمة_C1",
                  "قواعد معطيات متقدمة_C11",
                  "تقنية انترنت_C1",
                  "تقنية انترنت_C11",
                  "رؤية حاسوبية_C1",
                  "رؤية حاسوبية_C11",
                  "ادارة مشاريع هندسية_C1",
                  "ادارة مشاريع هندسية_C11",
                  "dsdsdsd_C1",
                  "dsdsdsd_C11"
              ],
              "student_name": "mohammed"
          },
          {
              "student_id": "6854a1928afa612a0e8c37e2",
              "year_group": 5,
              "enrolled_modules": [
                  "نظم تفرعية وموزعة_C1",
                  "نظم تفرعية وموزعة_C11",
                  "امن شبكات_C1",
                  "امن شبكات_C11",
                  "امن معلومات_C1",
                  "امن معلومات_C11",
                  "حوسبة مفتوحة المصدر_C1",
                  "حوسبة مفتوحة المصدر_C11",
                  "قواعد معطيات متقدمة_C1",
                  "قواعد معطيات متقدمة_C11",
                  "تقنية انترنت_C1",
                  "تقنية انترنت_C11",
                  "رؤية حاسوبية_C1",
                  "رؤية حاسوبية_C11",
                  "ادارة مشاريع هندسية_C1",
                  "ادارة مشاريع هندسية_C11",
                  "dsdsdsd_C1",
                  "dsdsdsd_C11"
              ],
              "student_name": "Ali Albayati"
          },
          {
              "student_id": "685734e837e9224871c4dda3",
              "year_group": 5,
              "enrolled_modules": [
                  "نظم تفرعية وموزعة_C1",
                  "نظم تفرعية وموزعة_C11",
                  "امن شبكات_C1",
                  "امن شبكات_C11",
                  "امن معلومات_C1",
                  "امن معلومات_C11",
                  "حوسبة مفتوحة المصدر_C1",
                  "حوسبة مفتوحة المصدر_C11",
                  "قواعد معطيات متقدمة_C1",
                  "قواعد معطيات متقدمة_C11",
                  "تقنية انترنت_C1",
                  "تقنية انترنت_C11",
                  "رؤية حاسوبية_C1",
                  "رؤية حاسوبية_C11",
                  "ادارة مشاريع هندسية_C1",
                  "ادارة مشاريع هندسية_C11",
                  "dsdsdsd_C1",
                  "dsdsdsd_C11"
              ],
              "student_name": "omar"
          },
          {
              "student_id": "6857351137e9224871c4ddb9",
              "year_group": 5,
              "enrolled_modules": [
                  "نظم تفرعية وموزعة_C1",
                  "نظم تفرعية وموزعة_C11",
                  "امن شبكات_C1",
                  "امن شبكات_C11",
                  "امن معلومات_C1",
                  "امن معلومات_C11",
                  "حوسبة مفتوحة المصدر_C1",
                  "حوسبة مفتوحة المصدر_C11",
                  "قواعد معطيات متقدمة_C1",
                  "قواعد معطيات متقدمة_C11",
                  "تقنية انترنت_C1",
                  "تقنية انترنت_C11",
                  "رؤية حاسوبية_C1",
                  "رؤية حاسوبية_C11",
                  "ادارة مشاريع هندسية_C1",
                  "ادارة مشاريع هندسية_C11",
                  "dsdsdsd_C1",
                  "dsdsdsd_C11"
              ],
              "student_name": "besher"
          },
          {
              "student_id": "6857355037e9224871c4ddda",
              "year_group": 5,
              "enrolled_modules": [
                  "نظم تفرعية وموزعة_C1",
                  "نظم تفرعية وموزعة_C11",
                  "امن شبكات_C1",
                  "امن شبكات_C11",
                  "امن معلومات_C1",
                  "امن معلومات_C11",
                  "حوسبة مفتوحة المصدر_C1",
                  "حوسبة مفتوحة المصدر_C11",
                  "قواعد معطيات متقدمة_C1",
                  "قواعد معطيات متقدمة_C11",
                  "تقنية انترنت_C1",
                  "تقنية انترنت_C11",
                  "رؤية حاسوبية_C1",
                  "رؤية حاسوبية_C11",
                  "ادارة مشاريع هندسية_C1",
                  "ادارة مشاريع هندسية_C11",
                  "dsdsdsd_C1",
                  "dsdsdsd_C11"
              ],
              "student_name": "zakarya"
          }
      ],
      "modules": [
          {
              "module_id": "فيزياء 1_C1",
              "module_code": "PHS105_C1",
              "module_name": "فيزياء 1_C1",
              "teacher_id": "685722fd37e9224871c4da76",
              "teacher_name": "Basema Herballi",
              "doctor_id": "68571bc037e9224871c4d81f",
              "doctor_name": "Abdallah taleb",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "فيزياء 1"
          },
          {
              "module_id": "مبادئ اتصالات_C1",
              "module_code": "ITC311_C1",
              "module_name": "مبادئ اتصالات_C1",
              "teacher_id": "6857234337e9224871c4da96",
              "teacher_name": "Esraa farran",
              "doctor_id": "685498efa5416e17380aecdd",
              "doctor_name": "Abd Alkader Tesqia",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "مبادئ اتصالات"
          },
          {
              "module_id": "أسس كهربائية_C1",
              "module_code": "ELC120_C1",
              "module_name": "أسس كهربائية_C1",
              "teacher_id": "6857260437e9224871c4dbc0",
              "teacher_name": "Mohhamed Zedan",
              "doctor_id": "68571d2e37e9224871c4d89e",
              "doctor_name": "Riyad AL Mustafa",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "أسس كهربائية"
          },
          {
              "module_id": "نظم خبيرة_C1",
              "module_code": "ITC418_C1",
              "module_name": "نظم خبيرة_C1",
              "teacher_id": "685721dd37e9224871c4da2b",
              "teacher_name": "Malak Salouh",
              "doctor_id": "68571c4537e9224871c4d833",
              "doctor_name": "Abd Elkader Jokhadar",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "نظم خبيرة"
          },
          {
              "module_id": "معالجة اشارة رقمية_C1",
              "module_code": "ITC212_C1",
              "module_name": "معالجة اشارة رقمية_C1",
              "teacher_id": "6857280f37e9224871c4dc09",
              "teacher_name": "Nour Kanaan",
              "doctor_id": "685498efa5416e17380aecdd",
              "doctor_name": "Abd Alkader Tesqia",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "معالجة اشارة رقمية"
          },
          {
              "module_id": "انكليزي 3_C1",
              "module_code": "ENG110_C1",
              "module_name": "انكليزي 3_C1",
              "teacher_id": "685720c637e9224871c4d9c8",
              "teacher_name": "Bassam Othmani",
              "doctor_id": "68571c9437e9224871c4d84f",
              "doctor_name": "Yaser Estanboli",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "انكليزي 3"
          },
          {
              "module_id": "تقنية وسائط متعددة_C1",
              "module_code": "ITC412_C1",
              "module_name": "تقنية وسائط متعددة_C1",
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "doctor_id": "68571cbb37e9224871c4d863",
              "doctor_name": "Mahmoud shaar",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "تقنية وسائط متعددة"
          },
          {
              "module_id": "تنظيم حاسوب_C1",
              "module_code": "ITC301_C1",
              "module_name": "تنظيم حاسوب_C1",
              "teacher_id": "6857226237e9224871c4da59",
              "teacher_name": "Iman Ktoa",
              "doctor_id": "68571cf637e9224871c4d880",
              "doctor_name": "Ayaman Naal",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "تنظيم حاسوب"
          },
          {
              "module_id": "نظم تفرعية وموزعة_C1",
              "module_code": "ITC507_C1",
              "module_name": "نظم تفرعية وموزعة_C1",
              "teacher_id": "6857226237e9224871c4da59",
              "teacher_name": "Iman Ktoa",
              "doctor_id": "68571cf637e9224871c4d880",
              "doctor_name": "Ayaman Naal",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "نظم تفرعية وموزعة"
          },
          {
              "module_id": "نظم تفرعية وموزعة_C11",
              "module_code": "ITC507_C11",
              "module_name": "نظم تفرعية وموزعة_C11",
              "teacher_id": "6857226237e9224871c4da59",
              "teacher_name": "Iman Ktoa",
              "doctor_id": "68571cf637e9224871c4d880",
              "doctor_name": "Ayaman Naal",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "نظم تفرعية وموزعة"
          },
          {
              "module_id": "بنية حاسوب_C1",
              "module_code": "ITC322_C1",
              "module_name": "بنية حاسوب_C1",
              "teacher_id": "6857226237e9224871c4da59",
              "teacher_name": "Iman Ktoa",
              "doctor_id": "68571cf637e9224871c4d880",
              "doctor_name": "Ayaman Naal",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "بنية حاسوب"
          },
          {
              "module_id": "حقول_C1",
              "module_code": "ELC207_C1",
              "module_name": "حقول_C1",
              "teacher_id": "685724cd37e9224871c4db57",
              "teacher_name": "Abd alazez mansour",
              "doctor_id": "68571d2e37e9224871c4d89e",
              "doctor_name": "Riyad AL Mustafa",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "حقول"
          },
          {
              "module_id": "امن شبكات_C1",
              "module_code": "ITC518_C1",
              "module_name": "امن شبكات_C1",
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "doctor_id": "6857177f37e9224871c4d724",
              "doctor_name": "yahia freed",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "امن شبكات"
          },
          {
              "module_id": "امن شبكات_C11",
              "module_code": "ITC518_C11",
              "module_name": "امن شبكات_C11",
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "doctor_id": "6857177f37e9224871c4d724",
              "doctor_name": "yahia freed",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "امن شبكات"
          },
          {
              "module_id": "امن معلومات_C1",
              "module_code": "ITC509_C1",
              "module_name": "امن معلومات_C1",
              "teacher_id": "68572a5c37e9224871c4dc5a",
              "teacher_name": "Ghefar Alrefay",
              "doctor_id": "6857177f37e9224871c4d724",
              "doctor_name": "yahia freed",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "امن معلومات"
          },
          {
              "module_id": "امن معلومات_C11",
              "module_code": "ITC509_C11",
              "module_name": "امن معلومات_C11",
              "teacher_id": "68572a5c37e9224871c4dc5a",
              "teacher_name": "Ghefar Alrefay",
              "doctor_id": "6857177f37e9224871c4d724",
              "doctor_name": "yahia freed",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "امن معلومات"
          },
          {
              "module_id": "شبكات 2_C1",
              "module_code": "ITC416_C1",
              "module_name": "شبكات 2_C1",
              "teacher_id": "6857245537e9224871c4db19",
              "teacher_name": "Shayar Qaryouz",
              "doctor_id": "6857177f37e9224871c4d724",
              "doctor_name": "yahia freed",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "شبكات 2"
          },
          {
              "module_id": "حوسبة مفتوحة المصدر_C1",
              "module_code": "ITC505_C1",
              "module_name": "حوسبة مفتوحة المصدر_C1",
              "teacher_id": "685725ea37e9224871c4dbb2",
              "teacher_name": "Salma salem",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "حوسبة مفتوحة المصدر"
          },
          {
              "module_id": "حوسبة مفتوحة المصدر_C11",
              "module_code": "ITC505_C11",
              "module_name": "حوسبة مفتوحة المصدر_C11",
              "teacher_id": "685725ea37e9224871c4dbb2",
              "teacher_name": "Salma salem",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "حوسبة مفتوحة المصدر"
          },
          {
              "module_id": "قواعد معطيات متقدمة_C1",
              "module_code": "ITC503_C1",
              "module_name": "قواعد معطيات متقدمة_C1",
              "teacher_id": "6857251f37e9224871c4db6c",
              "teacher_name": "Talal Arnos",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "قواعد معطيات متقدمة"
          },
          {
              "module_id": "قواعد معطيات متقدمة_C11",
              "module_code": "ITC503_C11",
              "module_name": "قواعد معطيات متقدمة_C11",
              "teacher_id": "6857251f37e9224871c4db6c",
              "teacher_name": "Talal Arnos",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "قواعد معطيات متقدمة"
          },
          {
              "module_id": "اتصالات رقمية_C1",
              "module_code": "ITC318_C1",
              "module_name": "اتصالات رقمية_C1",
              "teacher_id": "68572a5c37e9224871c4dc5a",
              "teacher_name": "Ghefar Alrefay",
              "doctor_id": "6857188a37e9224871c4d752",
              "doctor_name": "Razan fattal",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "اتصالات رقمية"
          },
          {
              "module_id": "إشارات ونظم_C1",
              "module_code": "ITC203_C1",
              "module_name": "إشارات ونظم_C1",
              "teacher_id": "68571aaa37e9224871c4d7da",
              "teacher_name": "Amera Ibrahim",
              "doctor_id": "68571d6837e9224871c4d8b4",
              "doctor_name": "Abd almonaem",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "إشارات ونظم"
          },
          {
              "module_id": "نظرية معلومات_C1",
              "module_code": "ITC214_C1",
              "module_name": "نظرية معلومات_C1",
              "teacher_id": "6857234337e9224871c4da96",
              "teacher_name": "Esraa farran",
              "doctor_id": "68571d6837e9224871c4d8b4",
              "doctor_name": "Abd almonaem",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "نظرية معلومات"
          },
          {
              "module_id": "مقاسم هاتفية_C1",
              "module_code": "ITC414_C1",
              "module_name": "مقاسم هاتفية_C1",
              "teacher_id": "68571b2437e9224871c4d7ea",
              "teacher_name": "Ismail",
              "doctor_id": "6857181b37e9224871c4d73e",
              "doctor_name": "Bader Alden Kasab",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "مقاسم هاتفية"
          },
          {
              "module_id": "تقنية انترنت_C1",
              "module_code": "ITC514_C1",
              "module_name": "تقنية انترنت_C1",
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "تقنية انترنت"
          },
          {
              "module_id": "تقنية انترنت_C11",
              "module_code": "ITC514_C11",
              "module_name": "تقنية انترنت_C11",
              "teacher_id": "68571b4037e9224871c4d7fa",
              "teacher_name": "Nour Zahra",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "تقنية انترنت"
          },
          {
              "module_id": "الكترونيات 2_C1",
              "module_code": "ELC313_C1",
              "module_name": "الكترونيات 2_C1",
              "teacher_id": "68571b9137e9224871c4d810",
              "teacher_name": "Mohammed Hesno",
              "doctor_id": "6857181b37e9224871c4d73e",
              "doctor_name": "Bader Alden Kasab",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "الكترونيات 2"
          },
          {
              "module_id": "برمجة غرضية_C1",
              "module_code": "ITC209_C1",
              "module_name": "برمجة غرضية_C1",
              "teacher_id": "6857239737e9224871c4dab8",
              "teacher_name": "Sara Karoom",
              "doctor_id": "6857199337e9224871c4d777",
              "doctor_name": "Hanadi jadeba",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "برمجة غرضية"
          },
          {
              "module_id": "مهارات حاسوب_C1",
              "module_code": "ITC100_C1",
              "module_name": "مهارات حاسوب_C1",
              "teacher_id": "685724aa37e9224871c4db49",
              "teacher_name": "Reham Mazketly",
              "doctor_id": "6857200137e9224871c4d97f",
              "doctor_name": "Hussen aljassem",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "مهارات حاسوب"
          },
          {
              "module_id": "خوارزميات_C1",
              "module_code": "ITC218_C1",
              "module_name": "خوارزميات_C1",
              "teacher_id": "685725b237e9224871c4db90",
              "teacher_name": "Mujahed Jessry",
              "doctor_id": "6857199337e9224871c4d777",
              "doctor_name": "Hanadi jadeba",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "خوارزميات"
          },
          {
              "module_id": "وثوقية وكشف الاعطال_C1",
              "module_code": "ELC324_C1",
              "module_name": "وثوقية وكشف الاعطال_C1",
              "teacher_id": "6857248e37e9224871c4db37",
              "teacher_name": "Abeer",
              "doctor_id": "6857248e37e9224871c4db37",
              "doctor_name": "Abeer",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "وثوقية وكشف الاعطال"
          },
          {
              "module_id": "رؤية حاسوبية_C1",
              "module_code": "ITC512_C1",
              "module_name": "رؤية حاسوبية_C1",
              "teacher_id": "6857245537e9224871c4db19",
              "teacher_name": "Shayar Qaryouz",
              "doctor_id": "68571de637e9224871c4d8ec",
              "doctor_name": "Fatema",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "رؤية حاسوبية"
          },
          {
              "module_id": "رؤية حاسوبية_C11",
              "module_code": "ITC512_C11",
              "module_name": "رؤية حاسوبية_C11",
              "teacher_id": "6857245537e9224871c4db19",
              "teacher_name": "Shayar Qaryouz",
              "doctor_id": "68571de637e9224871c4d8ec",
              "doctor_name": "Fatema",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "رؤية حاسوبية"
          },
          {
              "module_id": "نمذجة ومحاكاة متقدمة_C1",
              "module_code": "ITC417_C1",
              "module_name": "نمذجة ومحاكاة متقدمة_C1",
              "teacher_id": "685725ea37e9224871c4dbb2",
              "teacher_name": "Salma salem",
              "doctor_id": "6857199337e9224871c4d777",
              "doctor_name": "Hanadi jadeba",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "نمذجة ومحاكاة متقدمة"
          },
          {
              "module_id": "نمذجة ومحاكاة_C1",
              "module_code": "ITC403_C1",
              "module_name": "نمذجة ومحاكاة_C1",
              "teacher_id": "685725ea37e9224871c4dbb2",
              "teacher_name": "Salma salem",
              "doctor_id": "68571de637e9224871c4d8ec",
              "doctor_name": "Fatema",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "نمذجة ومحاكاة"
          },
          {
              "module_id": "رياضيات 2_C1",
              "module_code": "MTH110_C1",
              "module_name": "رياضيات 2_C1",
              "teacher_id": "685720af37e9224871c4d9ba",
              "teacher_name": "Basheer Kharrat",
              "doctor_id": "685720af37e9224871c4d9ba",
              "doctor_name": "Basheer Kharrat",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "رياضيات 2"
          },
          {
              "module_id": "رياضيات 3_C1",
              "module_code": "MTH115_C1",
              "module_name": "رياضيات 3_C1",
              "teacher_id": "685720af37e9224871c4d9ba",
              "teacher_name": "Basheer Kharrat",
              "doctor_id": "685720af37e9224871c4d9ba",
              "doctor_name": "Basheer Kharrat",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "رياضيات 3"
          },
          {
              "module_id": "مترجمات_C1",
              "module_code": "ITC307_C1",
              "module_name": "مترجمات_C1",
              "teacher_id": "685721af37e9224871c4da1f",
              "teacher_name": "Anas Rukby",
              "doctor_id": "6857199337e9224871c4d777",
              "doctor_name": "Hanadi jadeba",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "مترجمات"
          },
          {
              "module_id": "ادارة مشاريع هندسية_C1",
              "module_code": "ITC000_C1",
              "module_name": "ادارة مشاريع هندسية_C1",
              "teacher_id": "68571efc37e9224871c4d92d",
              "teacher_name": "Samer Khangi",
              "doctor_id": "68571efc37e9224871c4d92d",
              "doctor_name": "Samer Khangi",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "ادارة مشاريع هندسية"
          },
          {
              "module_id": "ادارة مشاريع هندسية_C11",
              "module_code": "ITC000_C11",
              "module_name": "ادارة مشاريع هندسية_C11",
              "teacher_id": "68571efc37e9224871c4d92d",
              "teacher_name": "Samer Khangi",
              "doctor_id": "68571efc37e9224871c4d92d",
              "doctor_name": "Samer Khangi",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "ادارة مشاريع هندسية"
          },
          {
              "module_id": "مبادئ برمجة_C1",
              "module_code": "ITC115_C1",
              "module_name": "مبادئ برمجة_C1",
              "teacher_id": "685725b237e9224871c4db90",
              "teacher_name": "Mujahed Jessry",
              "doctor_id": "68571efc37e9224871c4d92d",
              "doctor_name": "Samer Khangi",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "مبادئ برمجة"
          },
          {
              "module_id": "نظم تشغيل_C1",
              "module_code": "ITC407_C1",
              "module_name": "نظم تشغيل_C1",
              "teacher_id": "6857245537e9224871c4db19",
              "teacher_name": "Shayar Qaryouz",
              "doctor_id": "68571efc37e9224871c4d92d",
              "doctor_name": "Samer Khangi",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "نظم تشغيل"
          },
          {
              "module_id": "مبادئ حاسوب_C1",
              "module_code": "ITC110_C1",
              "module_name": "مبادئ حاسوب_C1",
              "teacher_id": "6857200137e9224871c4d97f",
              "teacher_name": "Hussen aljassem",
              "doctor_id": "6857200137e9224871c4d97f",
              "doctor_name": "Hussen aljassem",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "مبادئ حاسوب"
          },
          {
              "module_id": "فيزياء 2_C1",
              "module_code": "PHS110_C1",
              "module_name": "فيزياء 2_C1",
              "teacher_id": "685722fd37e9224871c4da76",
              "teacher_name": "Basema Herballi",
              "doctor_id": "68571f5c37e9224871c4d95b",
              "doctor_name": "Jamal alshar",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "فيزياء 2"
          },
          {
              "module_id": "اتصالات لاسلكية_C1",
              "module_code": "ITC422_C1",
              "module_name": "اتصالات لاسلكية_C1",
              "teacher_id": "68571f8837e9224871c4d96d",
              "teacher_name": "abd albaset haider",
              "doctor_id": "68571f8837e9224871c4d96d",
              "doctor_name": "abd albaset haider",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "اتصالات لاسلكية"
          },
          {
              "module_id": "نظم منطقية ودارات رقمية_C1",
              "module_code": "ITC216_C1",
              "module_name": "نظم منطقية ودارات رقمية_C1",
              "teacher_id": "68571aaa37e9224871c4d7da",
              "teacher_name": "Amera Ibrahim",
              "doctor_id": "68571efc37e9224871c4d92d",
              "doctor_name": "Samer Khangi",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "نظم منطقية ودارات رقمية"
          },
          {
              "module_id": "برمجيات 1_C1",
              "module_code": "ITC326_C1",
              "module_name": "برمجيات 1_C1",
              "teacher_id": "6857228937e9224871c4da68",
              "teacher_name": "Hazar",
              "doctor_id": "6857203937e9224871c4d99a",
              "doctor_name": "Mohammed Khatib",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "برمجيات 1"
          },
          {
              "module_id": "تحكم منطقي_C1",
              "module_code": "ITC316_C1",
              "module_name": "تحكم منطقي_C1",
              "teacher_id": "6857212637e9224871c4d9fe",
              "teacher_name": "Ola Ibrahim",
              "doctor_id": "6857212637e9224871c4d9fe",
              "doctor_name": "Ola Ibrahim",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "تحكم منطقي"
          },
          {
              "module_id": "ملائمة_C1",
              "module_code": "ITC314_C1",
              "module_name": "ملائمة_C1",
              "teacher_id": "6857212637e9224871c4d9fe",
              "teacher_name": "Ola Ibrahim",
              "doctor_id": "6857212637e9224871c4d9fe",
              "doctor_name": "Ola Ibrahim",
              "enrollment": 0,
              "year_groups": [
                  3
              ],
              "branch_type": "theoretical",
              "parent_module": "ملائمة"
          },
          {
              "module_id": "امواج كروية وهوائيات_C1",
              "module_code": "ITC409_C1",
              "module_name": "امواج كروية وهوائيات_C1",
              "teacher_id": "68571f8837e9224871c4d96d",
              "teacher_name": "abd albaset haider",
              "doctor_id": "68571f8837e9224871c4d96d",
              "doctor_name": "abd albaset haider",
              "enrollment": 0,
              "year_groups": [
                  4
              ],
              "branch_type": "theoretical",
              "parent_module": "امواج كروية وهوائيات"
          },
          {
              "module_id": "الكترونيات 1_C1",
              "module_code": "ELC222_C1",
              "module_name": "الكترونيات 1_C1",
              "teacher_id": "6857260437e9224871c4dbc0",
              "teacher_name": "Mohhamed Zedan",
              "doctor_id": "6857211537e9224871c4d9ec",
              "doctor_name": "Aref Neama",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "الكترونيات 1"
          },
          {
              "module_id": "رياضيات 1_C1",
              "module_code": "MTH105_C1",
              "module_name": "رياضيات 1_C1",
              "teacher_id": "6857214337e9224871c4da0d",
              "teacher_name": "Ahmad zeqzq",
              "doctor_id": "6857214337e9224871c4da0d",
              "doctor_name": "Ahmad zeqzq",
              "enrollment": 0,
              "year_groups": [
                  1
              ],
              "branch_type": "theoretical",
              "parent_module": "رياضيات 1"
          },
          {
              "module_id": "احصاء_C1",
              "module_code": "MTH111_C1",
              "module_name": "احصاء_C1",
              "teacher_id": "6857216a37e9224871c4da15",
              "teacher_name": "Mohhamed Kebya",
              "doctor_id": "6857216a37e9224871c4da15",
              "doctor_name": "Mohhamed Kebya",
              "enrollment": 0,
              "year_groups": [
                  2
              ],
              "branch_type": "theoretical",
              "parent_module": "احصاء"
          },
          {
              "module_id": "dsdsdsd_C1",
              "module_code": "DSDSD_C1",
              "module_name": "dsdsdsd_C1",
              "teacher_id": "68571aaa37e9224871c4d7da",
              "teacher_name": "Amera Ibrahim",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "theoretical",
              "parent_module": "dsdsdsd"
          },
          {
              "module_id": "dsdsdsd_C11",
              "module_code": "DSDSD_C11",
              "module_name": "dsdsdsd_C11",
              "teacher_id": "68571aaa37e9224871c4d7da",
              "teacher_name": "Amera Ibrahim",
              "doctor_id": "684f4c65b9f6937dcd08aa1b",
              "doctor_name": "Iyad Hilaly",
              "enrollment": 5,
              "year_groups": [
                  5
              ],
              "branch_type": "practical",
              "parent_module": "dsdsdsd"
          }
      ]
  }


    solver = EnhancedUniversityScheduler()
    result = solver.solve_timetable(sample_input)
    
    # Print results
    print("="*80)
    print("ENHANCED MULTI-SOLUTION TIMETABLE SOLVER RESULTS")
    print("="*80)
    print(json.dumps(result, indent=2))