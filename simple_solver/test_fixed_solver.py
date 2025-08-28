#!/usr/bin/env python3
"""
Test script for Fixed Timetable Solver
Tests hard constraint enforcement for final year student priority
"""

import requests
import json
import time
from datetime import datetime

# Test data for fixed solver
FIXED_TEST_DATA = {
    "schedule_parameters": {
        "days": [
            "Monday",
            "Tuesday", 
            "Wednesday",
            "Friday"
        ],
        "time_slots": [
            "08:30",
            "10:00", 
            "11:45",
            "13:15"
        ],
        "practical_sessions_per_theoretical": 1
    },
    "rooms": [
        {
            "room_id": "room_001",
            "room_name": "Hall A",
            "capacity": 50,
            "type": "theoretical"
        },
        {
            "room_id": "room_002", 
            "room_name": "Hall B",
            "capacity": 40,
            "type": "theoretical"
        },
        {
            "room_id": "room_003",
            "room_name": "Lab 1",
            "capacity": 20,
            "type": "lab"
        },
        {
            "room_id": "room_004",
            "room_name": "Lab 2", 
            "capacity": 20,
            "type": "lab"
        }
    ],
    "teachers": [
        {
            "teacher_id": "teacher_001",
            "teacher_name": "Dr. Ahmad",
            "availability": {
                "Monday": {
                    "08:30": True,
                    "10:00": True,
                    "11:45": False,
                    "13:15": False
                },
                "Tuesday": {
                    "08:30": False,
                    "10:00": True,
                    "11:45": True,
                    "13:15": False
                },
                "Wednesday": {
                    "08:30": True,
                    "10:00": False,
                    "11:45": True,
                    "13:15": True
                },
                "Friday": {
                    "08:30": False,
                    "10:00": False,
                    "11:45": False,
                    "13:15": True
                }
            }
        },
        {
            "teacher_id": "teacher_002",
            "teacher_name": "Dr. Mohammed",
            "availability": {
                "Monday": {
                    "08:30": False,
                    "10:00": False,
                    "11:45": True,
                    "13:15": True
                },
                "Tuesday": {
                    "08:30": True,
                    "10:00": False,
                    "11:45": False,
                    "13:15": True
                },
                "Wednesday": {
                    "08:30": False,
                    "10:00": True,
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
        }
    ],
    "students": [
        {
            "student_id": "student_001",
            "year_group": 5,
            "enrolled_modules": [
                "Advanced Networks",
                "Information Security"
            ],
            "student_name": "Ali (Final Year)"
        },
        {
            "student_id": "student_002",
            "year_group": 5,
            "enrolled_modules": [
                "Advanced Networks",
                "Database Systems"
            ],
            "student_name": "Sara (Final Year)"
        }
    ],
    "modules": [
        {
            "module_id": "Advanced Networks",
            "module_code": "CS501",
            "module_name": "Advanced Networks",
            "teacher_id": "teacher_001",
            "teacher_name": "Dr. Ahmad",
            "type": "core",
            "enrollment": 25,
            "year_groups": [5],
            "theoretical_sessions": 2,
            "practical_sessions_per_theoretical": 1
        },
        {
            "module_id": "Information Security",
            "module_code": "CS502",
            "module_name": "Information Security",
            "teacher_id": "teacher_002",
            "teacher_name": "Dr. Mohammed",
            "type": "core",
            "enrollment": 20,
            "year_groups": [5],
            "theoretical_sessions": 2,
            "practical_sessions_per_theoretical": 1
        },
        {
            "module_id": "Database Systems",
            "module_code": "CS503",
            "module_name": "Database Systems",
            "teacher_id": "teacher_001",
            "teacher_name": "Dr. Ahmad",
            "type": "core", 
            "enrollment": 15,
            "year_groups": [5],
            "theoretical_sessions": 2,
            "practical_sessions_per_theoretical": 1
        }
    ]
}

def test_fixed_solver_health():
    """Test if the fixed solver is running"""
    try:
        print("🔍 Testing fixed solver health...")
        response = requests.get("http://localhost:5002/health", timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Fixed solver is healthy: {data['service']} v{data['version']}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ Could not connect to fixed solver: {e}")
        print("💡 Make sure to run: python timetable_dev_solver_fixed.py")
        return False

def check_time_distribution(assignments):
    """Check if sessions are properly distributed across time slots"""
    time_distribution = {}
    for assignment in assignments:
        time_key = f"{assignment['day']} {assignment['time_slot']}"
        time_distribution[time_key] = time_distribution.get(time_key, 0) + 1
    
    print(f"   📊 Time distribution:")
    total_slots_used = len(time_distribution)
    max_sessions_per_slot = max(time_distribution.values()) if time_distribution else 0
    
    for time_slot, count in sorted(time_distribution.items()):
        print(f"     {time_slot}: {count} sessions")
    
    # Check if distribution is reasonable
    if total_slots_used >= 2 and max_sessions_per_slot <= 3:
        print(f"   ✅ Good time distribution: {total_slots_used} slots used, max {max_sessions_per_slot} per slot")
        return True
    elif total_slots_used == 1:
        print(f"   ❌ Poor time distribution: All sessions in 1 slot")
        return False
    else:
        print(f"   ⚠️  Acceptable distribution: {total_slots_used} slots used")
        return True

def check_final_year_conflicts_fixed(assignments):
    """Check for final year student conflicts in fixed solver output"""
    # Get all final year students and their enrolled modules
    final_year_students = {}
    for student in FIXED_TEST_DATA["students"]:
        if student["year_group"] == 5:  # Final year
            final_year_students[student["student_id"]] = {
                "name": student["student_name"],
                "modules": student["enrolled_modules"]
            }
    
    # Group assignments by time slot
    time_slot_assignments = {}
    for assignment in assignments:
        time_key = f"{assignment['day']}_{assignment['time_slot']}"
        if time_key not in time_slot_assignments:
            time_slot_assignments[time_key] = []
        time_slot_assignments[time_key].append(assignment)
    
    conflicts = 0
    
    # Check each time slot for conflicts
    for time_key, slot_assignments in time_slot_assignments.items():
        if len(slot_assignments) <= 1:
            continue
            
        # Check if any final year student is enrolled in multiple modules at this time
        for student_id, student_info in final_year_students.items():
            conflicting_modules = []
            for assignment in slot_assignments:
                module_id = assignment.get("module_id", "")
                if module_id in student_info["modules"]:
                    conflicting_modules.append(module_id)
            
            if len(conflicting_modules) > 1:
                conflicts += 1
                print(f"   🚨 CONFLICT: {student_info['name']} has {len(conflicting_modules)} modules at {time_key.replace('_', ' ')}")
                print(f"      Conflicting modules: {', '.join(conflicting_modules)}")
    
    return conflicts

def test_fixed_solving():
    """Test the fixed solving endpoint"""
    try:
        print("\n🔧 Testing FIXED solving with hard constraints...")
        start_time = time.time()
        
        response = requests.post(
            "http://localhost:5002/solve-fixed",
            json=FIXED_TEST_DATA,
            timeout=120
        )
        
        solve_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get("status") == "success":
                solution = data.get("solution", {})
                stats = solution.get("stats", {})
                assignments = solution.get("assignments", [])
                unscheduled = solution.get("unscheduled", [])
                metadata = solution.get("metadata", {})
                
                print(f"✅ Fixed solving successful in {solve_time:.2f}s:")
                print(f"   - Total sessions: {stats.get('total_sessions', 0)}")
                print(f"   - Scheduled: {stats.get('scheduled_count', 0)}")
                print(f"   - Unscheduled: {len(unscheduled)}")
                print(f"   - Conflicts: {stats.get('conflict_count', 0)} (should be 0)")
                print(f"   - Scheduling rate: {stats.get('scheduling_rate', 0):.1%}")
                print(f"   - Quality score: {stats.get('quality_score', 0)}")
                print(f"   - Constraint type: {metadata.get('constraint_type', 'unknown')}")
                
                # Check time distribution
                distribution_ok = check_time_distribution(assignments)
                
                # CRITICAL: Check final year student conflicts
                final_year_conflicts = check_final_year_conflicts_fixed(assignments)
                if final_year_conflicts == 0:
                    print(f"   ✅ FINAL YEAR PRIORITY: No conflicts for final year students")
                    conflicts_ok = True
                else:
                    print(f"   ❌ CRITICAL: {final_year_conflicts} conflicts found for final year students!")
                    conflicts_ok = False
                
                # Show unscheduled sessions if any
                if unscheduled:
                    print(f"   📋 Unscheduled sessions:")
                    for session in unscheduled[:3]:  # Show first 3
                        print(f"     - {session.get('session_id', 'unknown')}: {session.get('reason', 'unknown')}")
                    if len(unscheduled) > 3:
                        print(f"     ... and {len(unscheduled) - 3} more")
                
                return conflicts_ok and distribution_ok
                
            elif data.get("status") == "no_solution":
                print(f"❌ No feasible solution found: {data.get('message', 'Unknown reason')}")
                print("   This might be expected with hard constraints if the problem is over-constrained")
                return False
            else:
                print(f"❌ Solving failed: {data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"❌ Solving request failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Solving request failed: {e}")
        return False

def main():
    """Run comprehensive tests for fixed solver"""
    print("=" * 70)
    print("🔧 FIXED TIMETABLE SOLVER TESTING")
    print("   Testing HARD constraint enforcement")
    print("   Final year student priority protection")
    print("=" * 70)
    
    # Test 1: Health check
    if not test_fixed_solver_health():
        print("\n❌ Cannot proceed without healthy fixed solver")
        return False
    
    # Test 2: Fixed solving
    if not test_fixed_solving():
        print("\n❌ Fixed solving test failed")
        return False
    
    print("\n" + "=" * 70)
    print("🎉 FIXED SOLVER TESTS COMPLETED!")
    print("✅ Hard constraint enforcement verified")
    print("✅ Final year student priority protection working")
    print("✅ Time distribution enforcement working")
    print("=" * 70)
    
    return True

if __name__ == "__main__":
    success = main()
    if not success:
        print("\n💡 Troubleshooting tips:")
        print("1. Make sure the fixed solver is running: python timetable_dev_solver_fixed.py")
        print("2. Check that port 5002 is not blocked")
        print("3. Verify the solver logs for any constraint violations")
        exit(1) 