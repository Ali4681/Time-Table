# 🎯 UNIVERSITY TIMETABLING CSP SOLVER SPECIFICATION

## 📋 **PROBLEM DESCRIPTION**

Generate a **university timetabling CSP solver** using Google OR-Tools that schedules academic sessions while respecting hard constraints and optimizing for quality. The solver must handle **final year student priority** with **zero tolerance for conflicts**.

---

## 🚀 **QUICK START EXAMPLE**

```python
# Example usage of the generated solver
from solver import UniversityTimetableSolver
import json

# Load input data
with open('input_data.json', 'r') as f:
    input_data = json.load(f)

# Initialize and solve
solver = UniversityTimetableSolver()
result = solver.solve_timetable(input_data)

# Check results
if result["success"]:
    print(f"✅ Scheduled {result['solution']['stats']['scheduled_count']} sessions")
    print(f"🚨 Conflicts: {result['solution']['stats']['conflict_count']}")

    # Save results
    with open('timetable_result.json', 'w') as f:
        json.dump(result, f, indent=2)
else:
    print(f"❌ Solving failed: {result['error']}")
```

---

## 📦 **REQUIRED DEPENDENCIES**

```python
# requirements.txt
ortools>=9.0.0
flask>=2.0.0  # If creating web API
flask-cors>=4.0.0  # For web API
numpy>=1.20.0  # For data processing
pandas>=1.3.0  # Optional: for data analysis
```

---

## 📊 **INPUT DATA STRUCTURE**

```json
{
  "schedule_parameters": {
    "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    "time_slots": ["08:30", "10:00", "11:45", "13:15", "14:45"],
    "practical_sessions_per_theoretical": 1
  },
  "rooms": [
    {
      "room_id": "room_001",
      "room_name": "Hall A",
      "capacity": 150,
      "type": "theoretical" // "theoretical", "lab", "lecture_hall"
    }
  ],
  "teachers": [
    {
      "teacher_id": "teacher_001",
      "teacher_name": "Dr. Ahmad",
      "availability": {
        "Monday": {
          "08:30": true,
          "10:00": false,
          "11:45": true
        }
      }
    }
  ],
  "students": [
    {
      "student_id": "student_001",
      "year_group": 5, // Final year = 5 (HIGHEST PRIORITY)
      "enrolled_modules": ["CS501", "CS502"],
      "student_name": "Ali Hassan"
    }
  ],
  "modules": [
    {
      "module_id": "CS501",
      "module_name": "Advanced Networks",
      "teacher_id": "teacher_001",
      "theoretical_sessions": 2,
      "practical_sessions_per_theoretical": 1,
      "enrollment": 45,
      "year_groups": [5]
    }
  ]
}
```

---

## 🔀 **INTELLIGENT MODULE SPLITTING FLOW**

### **Problem**: When module enrollment exceeds available room capacities, the module must be intelligently split into multiple branches that can fit in available rooms.

### **Splitting Strategy**

#### **1. Pre-Solving Analysis**

```python
def analyze_splitting_requirements(modules, rooms):
    """Determine which modules need splitting based on room capacity constraints"""

    splitting_needed = []

    for module in modules:
        enrollment = module["enrollment"]

        # Find maximum theoretical room capacity
        max_theoretical_capacity = max([
            room["capacity"] for room in rooms
            if room["type"] in ["theoretical", "lecture_hall"]
        ])

        # Find maximum lab capacity
        max_lab_capacity = max([
            room["capacity"] for room in rooms
            if room["type"] in ["lab", "practical"]
        ])

        # Check if splitting is needed
        if (enrollment > max_theoretical_capacity or
            enrollment > max_lab_capacity):
            splitting_needed.append({
                "module": module,
                "theoretical_split_needed": enrollment > max_theoretical_capacity,
                "practical_split_needed": enrollment > max_lab_capacity
            })

    return splitting_needed
```

#### **2. Splitting Algorithm**

```python
def split_module_intelligently(module, rooms):
    """Split a module into multiple branches based on available room capacities"""

    enrollment = module["enrollment"]
    theoretical_sessions = module["theoretical_sessions"]
    practical_sessions = theoretical_sessions * module["practical_sessions_per_theoretical"]

    # Analyze available room capacities
    theoretical_rooms = [r for r in rooms if r["type"] in ["theoretical", "lecture_hall"]]
    lab_rooms = [r for r in rooms if r["type"] in ["lab", "practical"]]

    theoretical_capacities = sorted([r["capacity"] for r in theoretical_rooms], reverse=True)
    lab_capacities = sorted([r["capacity"] for r in lab_rooms], reverse=True)

    split_modules = []

    # Strategy 1: Split by room capacity tiers
    if enrollment > max(theoretical_capacities):
        # Create multiple theoretical branches
        remaining_students = enrollment
        branch_counter = 1

        for capacity in theoretical_capacities:
            if remaining_students <= 0:
                break

            branch_enrollment = min(remaining_students, capacity)

            # Create theoretical branch
            theoretical_branch = {
                "module_id": f"{module['module_id']}_C{branch_counter}",
                "module_name": f"{module['module_name']} (Group {branch_counter})",
                "teacher_id": module["teacher_id"],
                "theoretical_sessions": theoretical_sessions,
                "practical_sessions_per_theoretical": 0,  # No practicals for theoretical-only branches
                "enrollment": branch_enrollment,
                "year_groups": module["year_groups"],
                "type": "theoretical",
                "parent_module": module["module_id"],
                "branch_type": "theoretical",
                "branch_number": branch_counter
            }
            split_modules.append(theoretical_branch)

            remaining_students -= branch_enrollment
            branch_counter += 1

    # Strategy 2: Create practical branches
    if practical_sessions > 0:
        remaining_students = enrollment
        practical_branch_counter = 1

        for capacity in lab_capacities:
            if remaining_students <= 0:
                break

            branch_enrollment = min(remaining_students, capacity)

            # Create practical branch
            practical_branch = {
                "module_id": f"{module['module_id']}_C{practical_branch_counter}1",
                "module_name": f"{module['module_name']} (Lab {practical_branch_counter})",
                "teacher_id": module["teacher_id"],
                "theoretical_sessions": 0,  # No theory for practical-only branches
                "practical_sessions_per_theoretical": 1,  # Will be multiplied by practical_sessions
                "enrollment": branch_enrollment,
                "year_groups": module["year_groups"],
                "type": "practical",
                "parent_module": module["module_id"],
                "branch_type": "practical",
                "branch_number": practical_branch_counter,
                "practical_sessions": practical_sessions  # Total practical sessions needed
            }
            split_modules.append(practical_branch)

            remaining_students -= branch_enrollment
            practical_branch_counter += 1

    return split_modules
```

#### **3. Student Redistribution**

```python
def redistribute_students_across_branches(split_modules, students):
    """Redistribute students across split module branches"""

    updated_students = []

    for student in students:
        updated_modules = []

        for module_id in student["enrolled_modules"]:
            # Check if this module was split
            split_branches = [m for m in split_modules if m.get("parent_module") == module_id]

            if split_branches:
                # Assign student to appropriate branches
                theoretical_branches = [m for m in split_branches if m["branch_type"] == "theoretical"]
                practical_branches = [m for m in split_branches if m["branch_type"] == "practical"]

                # Assign to first available theoretical branch
                if theoretical_branches:
                    updated_modules.append(theoretical_branches[0]["module_id"])

                # Assign to first available practical branch
                if practical_branches:
                    updated_modules.append(practical_branches[0]["module_id"])
            else:
                # Module not split, keep original
                updated_modules.append(module_id)

        updated_student = student.copy()
        updated_student["enrolled_modules"] = updated_modules
        updated_students.append(updated_student)

    return updated_students
```

### **Splitting Patterns**

#### **Pattern 1: Capacity-Based Splitting**

```
Original Module: CS501 (150 students)
Available Rooms: Hall A (60), Hall B (50), Lab1 (25), Lab2 (20)

Split Result:
├── CS501_C1 (Theoretical, 60 students) → Hall A
├── CS501_C2 (Theoretical, 50 students) → Hall B
├── CS501_C3 (Theoretical, 40 students) → Hall A (different time)
├── CS501_C11 (Practical, 25 students) → Lab1
├── CS501_C21 (Practical, 25 students) → Lab2
├── CS501_C31 (Practical, 25 students) → Lab1 (different time)
└── CS501_C41 (Practical, 25 students) → Lab2 (different time)
```

#### **Pattern 2: Type-Based Splitting**

```
Original Module: CS502 (80 students)
Available Rooms: Large Hall (100), Lab1 (25), Lab2 (25)

Split Result:
├── CS502_C1 (Theoretical, 80 students) → Large Hall
├── CS502_C11 (Practical, 25 students) → Lab1
├── CS502_C21 (Practical, 25 students) → Lab2
└── CS502_C31 (Practical, 30 students) → Large Hall (if flexible)
```

### **Integration with CSP Solver**

#### **Pre-Processing Pipeline**

```python
def preprocess_with_splitting(input_data):
    """Complete preprocessing pipeline with intelligent splitting"""

    # 1. Analyze splitting requirements
    splitting_analysis = analyze_splitting_requirements(
        input_data["modules"],
        input_data["rooms"]
    )

    # 2. Apply splitting where needed
    split_modules = []
    unchanged_modules = []

    for module in input_data["modules"]:
        needs_splitting = any(
            analysis["module"]["module_id"] == module["module_id"]
            for analysis in splitting_analysis
        )

        if needs_splitting:
            branches = split_module_intelligently(module, input_data["rooms"])
            split_modules.extend(branches)
        else:
            unchanged_modules.append(module)

    # 3. Update student enrollments
    all_modules = unchanged_modules + split_modules
    updated_students = redistribute_students_across_branches(
        split_modules,
        input_data["students"]
    )

    # 4. Create updated input data
    processed_data = input_data.copy()
    processed_data["modules"] = all_modules
    processed_data["students"] = updated_students
    processed_data["splitting_report"] = {
        "modules_split": len([m for m in input_data["modules"] if any(
            analysis["module"]["module_id"] == m["module_id"]
            for analysis in splitting_analysis
        )]),
        "branches_created": len(split_modules),
        "splitting_strategy": "capacity_based_intelligent"
    }

    return processed_data
```

---

## 🔒 **HARD CONSTRAINTS (MUST BE ENFORCED)**

### **1. Room Conflicts**

- **Rule**: No two sessions can be in the same room at the same time
- **Implementation**: `session_i.room == session_j.room AND session_i.time == session_j.time` is **FORBIDDEN**

### **2. Teacher Conflicts**

- **Rule**: No teacher can teach two sessions simultaneously
- **Implementation**: `session_i.teacher == session_j.teacher AND session_i.time == session_j.time` is **FORBIDDEN**

### **3. Student Conflicts (CRITICAL - FINAL YEAR PRIORITY)**

- **Rule**: No student can attend two sessions simultaneously
- **Priority**: **ZERO TOLERANCE** for final year students (year_group = 5)
- **Implementation**: `student in session_i.students AND student in session_j.students AND session_i.time == session_j.time` is **FORBIDDEN**

### **4. Teacher Availability**

- **Rule**: Teachers can only teach when available
- **Implementation**: `session.time` must be in `teacher.availability[day][time_slot] == true`

### **5. Room Capacity**

- **Rule**: Session enrollment cannot exceed room capacity
- **Implementation**: `session.enrollment <= room.capacity`

### **6. Room Type Compatibility**

- **Rule**: Session type must match room type
- **Implementation**:
  - Theoretical sessions → rooms with type "theoretical" or "lecture_hall"
  - Practical sessions → rooms with type "lab"

### **7. Split Module Coordination**

- **Rule**: Split module branches must maintain logical relationships
- **Implementation**:
  - Students enrolled in original module must be enrolled in ALL relevant branches
  - Theoretical and practical branches of same module should be coordinated
  - Branch enrollments must not exceed original module enrollment

### **8. Split Branch Capacity Constraints**

- **Rule**: Each split branch must fit in available rooms of its type
- **Implementation**:
  - `branch.enrollment <= max_capacity_for_branch_type`
  - Theoretical branches → fit in theoretical rooms
  - Practical branches → fit in lab rooms

---

## 🎯 **MULTI-SOLUTION STRATEGY (CRITICAL REQUIREMENT)**

### **Problem**: Generate ALL possible timetables with different conflict levels and let the user choose the best approach.

### **Solution Approach**:

The solver must generate **multiple solutions** with varying conflict tolerance levels, from perfect (zero conflicts) to pragmatic (acceptable conflicts), giving users full visibility and choice.

### **Multi-Level Solving Strategy**

```python
def solve_multiple_conflict_levels(self, input_data):
    """Generate solutions with different conflict tolerance levels"""

    solutions_by_conflict_level = {}

    # Level 0: Perfect solution (zero conflicts) - IDEAL
    print("🎯 Attempting perfect solution (zero conflicts)...")
    perfect_solution = self._solve_with_hard_constraints(input_data)
    if perfect_solution:
        solutions_by_conflict_level[0] = perfect_solution

    # Level 1-5: Gradually allow more conflicts - PRAGMATIC
    for max_conflicts in [1, 2, 3, 5, 10]:
        print(f"🔧 Attempting solution with max {max_conflicts} conflicts...")
        solution = self._solve_with_conflict_limit(input_data, max_conflicts)
        if solution:
            actual_conflicts = len(solution["conflicts"])
            solutions_by_conflict_level[actual_conflicts] = solution

    # Level ∞: Best effort solution (unlimited conflicts) - FALLBACK
    print("⚠️ Attempting best-effort solution (unlimited conflicts)...")
    fallback_solution = self._solve_best_effort(input_data)
    if fallback_solution:
        actual_conflicts = len(fallback_solution["conflicts"])
        solutions_by_conflict_level[actual_conflicts] = fallback_solution

    return solutions_by_conflict_level
```

### **Conflict Tolerance Levels**

#### **Level 0: Perfect Solution (ZERO CONFLICTS)**

- **Target**: Final year students have absolutely no conflicts
- **Approach**: Hard constraints only, no compromises
- **Use Case**: Ideal scenario when sufficient resources available

#### **Level 1-2: Minimal Conflicts (LOW TOLERANCE)**

- **Target**: 1-2 carefully managed conflicts
- **Approach**: Allow minor conflicts for non-critical sessions
- **Use Case**: Nearly optimal with minimal trade-offs

#### **Level 3-5: Acceptable Conflicts (MEDIUM TOLERANCE)**

- **Target**: 3-5 strategic conflicts
- **Approach**: Balance between scheduling rate and conflict minimization
- **Use Case**: Practical compromise for resource-constrained scenarios

#### **Level 6-10: High Conflicts (HIGH TOLERANCE)**

- **Target**: 6-10 conflicts with clear prioritization
- **Approach**: Maximize scheduling rate while protecting final year students
- **Use Case**: Challenging scenarios requiring significant compromises

#### **Level ∞: Best Effort (UNLIMITED CONFLICTS)**

- **Target**: Schedule as many sessions as possible regardless of conflicts
- **Approach**: Soft constraints only, maximize utilization
- **Use Case**: Emergency fallback or analysis of maximum capacity

### **Conflict Categorization and Prioritization**

```python
def categorize_conflicts(self, conflicts, students):
    """Categorize conflicts by severity and impact"""

    categorized = {
        "critical": [],      # Final year student conflicts
        "major": [],         # Teacher double-booking
        "minor": [],         # Room conflicts (can be resolved)
        "negligible": []     # Non-final year student conflicts
    }

    for conflict in conflicts:
        if conflict["type"] == "student":
            student_id = conflict["student_id"]
            student = next((s for s in students if s["student_id"] == student_id), None)

            if student and student.get("year_group") == 5:  # Final year
                categorized["critical"].append(conflict)
            else:
                categorized["negligible"].append(conflict)

        elif conflict["type"] == "teacher":
            categorized["major"].append(conflict)

        elif conflict["type"] == "room":
            categorized["minor"].append(conflict)

    return categorized
```

### **User Decision Framework**

```python
def generate_decision_matrix(self, solutions_by_level):
    """Generate decision matrix for user to choose best solution"""

    decision_matrix = []

    for conflict_level, solution in sorted(solutions_by_level.items()):
        stats = solution["stats"]
        conflicts = solution["conflicts"]

        # Categorize conflicts
        categorized_conflicts = self.categorize_conflicts(conflicts, solution["students"])

        decision_option = {
            "conflict_level": conflict_level,
            "scheduling_rate": stats["scheduling_rate"],
            "total_sessions": stats["total_sessions"],
            "scheduled_sessions": stats["scheduled_count"],
            "unscheduled_sessions": len(solution["unscheduled"]),
            "conflict_breakdown": {
                "total_conflicts": len(conflicts),
                "critical_conflicts": len(categorized_conflicts["critical"]),
                "major_conflicts": len(categorized_conflicts["major"]),
                "minor_conflicts": len(categorized_conflicts["minor"]),
                "negligible_conflicts": len(categorized_conflicts["negligible"])
            },
            "recommendation": self._generate_recommendation(conflict_level, stats, categorized_conflicts),
            "trade_offs": self._analyze_trade_offs(solution),
            "solution_id": f"solution_{conflict_level}_conflicts"
        }

        decision_matrix.append(decision_option)

    return decision_matrix

def _generate_recommendation(self, conflict_level, stats, categorized_conflicts):
    """Generate recommendation for each solution"""

    if conflict_level == 0:
        return "🏆 IDEAL: Perfect solution with no conflicts. Recommended if achievable."

    elif conflict_level <= 2 and categorized_conflicts["critical"] == 0:
        return "✅ EXCELLENT: Near-perfect with minimal non-critical conflicts."

    elif conflict_level <= 5 and categorized_conflicts["critical"] <= 1:
        return "👍 GOOD: Acceptable compromise with manageable conflicts."

    elif categorized_conflicts["critical"] > 3:
        return "⚠️ CAUTION: High final year conflicts. Consider manual intervention."

    else:
        return "🔧 WORKABLE: Requires conflict resolution strategies."
```

---

## 🎯 **SOFT CONSTRAINTS (OPTIMIZATION OBJECTIVES)**

### **1. Schedule Distribution**

- Prefer spreading sessions across different time slots
- Avoid clustering all sessions at the same time

### **2. Consecutive Sessions**

- Prefer theoretical and practical sessions of the same module on the same day

### **3. Teacher Workload Balance**

- Distribute teaching load evenly across available time slots

### **4. Room Utilization**

- Optimize room usage efficiency

### **5. Conflict Minimization (When Conflicts Are Allowed)**

- Prioritize avoiding final year student conflicts
- Minimize teacher double-booking
- Prefer room conflicts over people conflicts

---

## 🔧 **CSP MODELING REQUIREMENTS**

### **Decision Variables**

```python
# For each session i:
session_vars[i] = {
    "room": model.NewIntVar(0, n_rooms - 1, f"room_{i}"),
    "time": model.NewIntVar(0, n_time_slots - 1, f"time_{i}"),
    "scheduled": model.NewBoolVar(f"scheduled_{i}")
}
```

### **Critical Constraint Implementation**

```python
# HARD CONSTRAINT: Student conflicts (ZERO TOLERANCE)
for student_id, session_indices in student_sessions.items():
    for i in range(len(session_indices)):
        for j in range(i + 1, len(session_indices)):
            sess_i, sess_j = session_indices[i], session_indices[j]

            # If both sessions are scheduled, they MUST be at different times
            both_scheduled = model.NewBoolVar(f"both_scheduled_student_{sess_i}_{sess_j}")
            model.AddBoolAnd([
                session_vars[sess_i]["scheduled"],
                session_vars[sess_j]["scheduled"]
            ]).OnlyEnforceIf(both_scheduled)

            # HARD CONSTRAINT: Different times required
            model.Add(
                session_vars[sess_i]["time"] != session_vars[sess_j]["time"]
            ).OnlyEnforceIf(both_scheduled)
```

---

## 📐 **SOLVER ARCHITECTURE**

### **Class Structure**

```python
class UniversityTimetableSolver:
    def __init__(self):
        # Initialize configuration

    def solve_timetable(self, input_data: dict) -> dict:
        # Main solving method with integrated splitting

        # 1. Pre-process with intelligent module splitting
        processed_data = self.preprocess_with_splitting(input_data)

        # 2. Generate sessions from split modules
        sessions = self._generate_sessions(
            processed_data["modules"],
            processed_data["students"],
            processed_data["rooms"]
        )

        # 3. Solve CSP with processed data
        solution = self._solve_csp(processed_data, sessions)

        # 4. Post-process results with splitting information
        return self._format_solution_with_splitting_info(solution, processed_data)

    def preprocess_with_splitting(self, input_data: dict) -> dict:
        # Apply intelligent module splitting before solving

    def _prepare_data(self, input_data: dict) -> dict:
        # Process and validate input data

    def _generate_sessions(self, modules, students, rooms) -> list:
        # Create session objects from modules (including split branches)

    def _create_csp_model(self, prepared_data, sessions) -> tuple:
        # Build the CSP model with constraints

    def _add_hard_constraints(self, model, session_vars, sessions, prepared_data):
        # Implement all hard constraints

    def _solve_model(self, model, session_vars) -> dict:
        # Solve and extract solution

    def _format_solution_with_splitting_info(self, solution, processed_data) -> dict:
        # Add splitting metadata to final solution
```

### **Session Generation Logic**

```python
# For each module, generate:
# - theoretical_sessions number of theoretical sessions
# - theoretical_sessions * practical_sessions_per_theoretical practical sessions

for module in modules:
    # Theoretical sessions
    for i in range(module["theoretical_sessions"]):
        session = {
            "session_id": f"session_{session_counter}",
            "module_id": module["module_id"],
            "teacher_id": module["teacher_id"],
            "students": [enrolled students],
            "type": "theoretical",
            "compatible_rooms": [rooms that match type and capacity]
        }

    # Practical sessions
    for i in range(theoretical_sessions * practical_per_theoretical):
        session = {
            "session_id": f"session_{session_counter}",
            "module_id": module["module_id"],
            "teacher_id": module["teacher_id"],
            "students": [enrolled students],
            "type": "practical",
            "compatible_rooms": [lab rooms that match capacity]
        }
```

---

## ⚡ **PERFORMANCE REQUIREMENTS**

### **Solver Configuration**

```python
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 60
solver.parameters.num_search_workers = 4  # Parallel solving
```

### **Scalability Targets**

- **Sessions**: Up to 500 sessions
- **Students**: Up to 1000 students
- **Teachers**: Up to 100 teachers
- **Rooms**: Up to 50 rooms
- **Time Slots**: Up to 30 time slots (6 days × 5 slots)

---

## 📤 **OUTPUT FORMAT**

```json
{
  "success": true,
  "solution": {
    "assignments": [
      {
        "session_id": "session_1",
        "module_id": "CS501_C1",
        "module_name": "Advanced Networks (Group 1)",
        "original_module_id": "CS501",
        "room_id": "room_001",
        "room_name": "Hall A",
        "day": "Monday",
        "time_slot": "08:30",
        "teacher_id": "teacher_001",
        "students": ["student_001", "student_002"],
        "student_count": 2,
        "type": "theoretical",
        "is_split_branch": true,
        "branch_type": "theoretical",
        "branch_number": 1
      }
    ],
    "unscheduled": [
      {
        "session_id": "session_5",
        "reason": "No compatible rooms available"
      }
    ],
    "conflicts": [], // Should be EMPTY for final year students
    "stats": {
      "total_sessions": 12,
      "scheduled_count": 11,
      "conflict_count": 0,
      "scheduling_rate": 0.917,
      "quality_score": 95.5
    },
    "splitting_report": {
      "modules_analyzed": 5,
      "modules_split": 2,
      "branches_created": 8,
      "splitting_strategy": "capacity_based_intelligent",
      "split_details": [
        {
          "original_module": "CS501",
          "enrollment": 150,
          "branches": [
            {
              "module_id": "CS501_C1",
              "type": "theoretical",
              "enrollment": 60,
              "sessions_created": 4
            },
            {
              "module_id": "CS501_C2",
              "type": "theoretical",
              "enrollment": 50,
              "sessions_created": 4
            },
            {
              "module_id": "CS501_C11",
              "type": "practical",
              "enrollment": 25,
              "sessions_created": 4
            }
          ]
        }
      ]
    }
  },
  "execution_time_ms": 1250
}
```

---

## 🚨 **CRITICAL REQUIREMENTS**

### **1. Final Year Student Priority**

- **ZERO TOLERANCE** for conflicts involving year_group = 5 students
- If a conflict-free solution cannot be found, prefer leaving sessions unscheduled rather than creating conflicts

### **2. Constraint Enforcement**

- Use **HARD constraints** (model.Add) not soft penalties
- Implement proper auxiliary variables for complex logical constraints
- Ensure time conflicts are impossible, not just penalized

### **3. Data Validation**

- Handle missing teacher availability gracefully
- Validate room compatibility before solving
- Check for duplicate time slots in input

### **4. Error Handling**

```python
try:
    # Solving logic
    pass
except Exception as e:
    return {
        "success": False,
        "error": str(e),
        "error_type": type(e).__name__
    }
```

---

## 🔍 **DEBUGGING FEATURES**

### **Constraint Violation Detection**

```python
def validate_solution(assignments):
    """Validate that solution has no constraint violations"""
    conflicts = []

    # Check time conflicts for each student
    time_slot_assignments = defaultdict(list)
    for assignment in assignments:
        time_key = f"{assignment['day']}_{assignment['time_slot']}"
        time_slot_assignments[time_key].append(assignment)

    # Detect student conflicts
    for time_key, slot_assignments in time_slot_assignments.items():
        students_in_slot = defaultdict(list)
        for assignment in slot_assignments:
            for student_id in assignment["students"]:
                students_in_slot[student_id].append(assignment["module_id"])

        for student_id, modules in students_in_slot.items():
            if len(modules) > 1:
                conflicts.append({
                    "type": "student_conflict",
                    "student_id": student_id,
                    "time": time_key,
                    "modules": modules
                })

    return conflicts
```

### **Split Module Validation**

```python
def validate_splitting_logic(original_modules, split_modules, students):
    """Validate that module splitting was done correctly"""

    validation_results = {
        "valid": True,
        "issues": []
    }

    # Check 1: All original modules with high enrollment were split
    for module in original_modules:
        enrollment = module["enrollment"]
        # Assume max room capacity is 100 for validation
        if enrollment > 100:
            split_branches = [m for m in split_modules if m.get("parent_module") == module["module_id"]]
            if not split_branches:
                validation_results["issues"].append(f"Module {module['module_id']} (enrollment: {enrollment}) should be split but wasn't")
                validation_results["valid"] = False

    # Check 2: Split branches have reasonable enrollments
    for module in split_modules:
        if module.get("parent_module"):
            if module["enrollment"] > 100:  # Assuming max room capacity
                validation_results["issues"].append(f"Split branch {module['module_id']} still has too high enrollment: {module['enrollment']}")
                validation_results["valid"] = False

    # Check 3: Students are properly enrolled in split branches
    for student in students:
        for module_id in student["enrolled_modules"]:
            # Check if this is a split branch
            if "_C" in module_id:
                parent_module = module_id.split("_C")[0]
                # Verify student was originally enrolled in parent module
                original_module = next((m for m in original_modules if m["module_id"] == parent_module), None)
                if original_module:
                    # Check if student should be in this branch
                    pass  # Additional validation logic here

    # Check 4: Branch naming convention
    for module in split_modules:
        if module.get("parent_module"):
            module_id = module["module_id"]
            if not ("_C" in module_id):
                validation_results["issues"].append(f"Split branch {module_id} doesn't follow naming convention (should contain '_C')")
                validation_results["valid"] = False

    # Check 5: Total enrollment preservation
    for original_module in original_modules:
        split_branches = [m for m in split_modules if m.get("parent_module") == original_module["module_id"]]
        if split_branches:
            total_split_enrollment = sum(branch["enrollment"] for branch in split_branches)
            if total_split_enrollment != original_module["enrollment"]:
                validation_results["issues"].append(f"Module {original_module['module_id']}: original enrollment {original_module['enrollment']} != total split enrollment {total_split_enrollment}")
                validation_results["valid"] = False

    return validation_results

def validate_branch_capacity_constraints(split_modules, rooms):
    """Validate that split branches can fit in available rooms"""

    validation_results = {
        "valid": True,
        "issues": []
    }

    # Group rooms by type
    theoretical_rooms = [r for r in rooms if r["type"] in ["theoretical", "lecture_hall"]]
    lab_rooms = [r for r in rooms if r["type"] in ["lab", "practical"]]

    max_theoretical_capacity = max([r["capacity"] for r in theoretical_rooms]) if theoretical_rooms else 0
    max_lab_capacity = max([r["capacity"] for r in lab_rooms]) if lab_rooms else 0

    for module in split_modules:
        if module.get("parent_module"):  # This is a split branch
            branch_type = module.get("branch_type", "unknown")
            enrollment = module["enrollment"]

            if branch_type == "theoretical" and enrollment > max_theoretical_capacity:
                validation_results["issues"].append(f"Theoretical branch {module['module_id']} (enrollment: {enrollment}) exceeds max theoretical room capacity ({max_theoretical_capacity})")
                validation_results["valid"] = False

            elif branch_type == "practical" and enrollment > max_lab_capacity:
                validation_results["issues"].append(f"Practical branch {module['module_id']} (enrollment: {enrollment}) exceeds max lab capacity ({max_lab_capacity})")
                validation_results["valid"] = False

    return validation_results
```

---

## 📋 **IMPLEMENTATION CHECKLIST**

### ✅ **Must Have**

- [ ] Hard constraint enforcement (no soft penalties)
- [ ] Final year student priority (zero conflicts)
- [ ] **Intelligent module splitting** when enrollment exceeds room capacity
- [ ] **Student redistribution** across split module branches
- [ ] Proper session generation from modules (including split branches)
- [ ] Teacher availability validation
- [ ] Room compatibility checking
- [ ] **Split branch coordination** and capacity validation
- [ ] Comprehensive error handling
- [ ] Solution validation function
- [ ] **Splitting report generation** with detailed branch information

### ✅ **Should Have**

- [ ] Performance optimization for large datasets
- [ ] Detailed logging and debugging output
- [ ] Multiple solution strategies (hard → soft fallback)
- [ ] Quality scoring and assessment
- [ ] Input data sanitization

### ✅ **Nice to Have**

- [ ] Preference optimization (consecutive sessions)
- [ ] Load balancing across time slots
- [ ] Room utilization optimization
- [ ] Multi-objective optimization

---

## 🎯 **SUCCESS CRITERIA**

### **Primary Goals**

1. **Zero conflicts** for final year students (year_group = 5)
2. **High scheduling rate** (>90% of sessions scheduled)
3. **Fast solving time** (<60 seconds for typical datasets)
4. **Proper time distribution** (not all sessions at same time)

### **Quality Metrics**

- **Constraint Compliance**: 100% for hard constraints
- **Scheduling Efficiency**: Maximize sessions scheduled
- **Solution Quality**: Balance between scheduling rate and constraint satisfaction
- **Performance**: Solve within reasonable time limits

---

## 🎯 **EXPECTED DELIVERABLE**

Claude should generate a **complete, working Python application** that:

✅ **Implements all hard constraints** with proper CSP modeling  
✅ **Handles module splitting** intelligently based on room capacities  
✅ **Provides comprehensive validation** of inputs and outputs  
✅ **Includes detailed error handling** and logging  
✅ **Supports both CLI and API usage** (Flask optional)  
✅ **Generates detailed reports** with splitting information  
✅ **Validates final solutions** for constraint compliance  
✅ **🚨 CRITICAL: Generates ALL possible solutions with different conflict levels**  
✅ **🚨 CRITICAL: Provides decision matrix for user to choose best approach**  
✅ **🚨 CRITICAL: Categorizes conflicts by severity (critical/major/minor/negligible)**

The generated solver should be **immediately usable** with the provided test data and easily integrable with your NestJS backend.

---

## 🚨 **MULTI-SOLUTION REQUIREMENT SUMMARY**

### **CRITICAL USER REQUIREMENT:**

> **"Generate all the possible timetables even the conflicted ones and let the user decide how to deal with the conflicts"**

### **Implementation Must Include:**

1. **Multiple Solving Strategies**:

   - Perfect solution (zero conflicts)
   - Low conflict solutions (1-2 conflicts)
   - Medium conflict solutions (3-5 conflicts)
   - High conflict solutions (6-10 conflicts)
   - Best effort solution (unlimited conflicts)

2. **Conflict Categorization**:

   - **Critical**: Final year student conflicts (HIGHEST PRIORITY)
   - **Major**: Teacher double-booking
   - **Minor**: Room conflicts (resolvable)
   - **Negligible**: Non-final year student conflicts

3. **User Decision Support**:

   - Decision matrix with all solution options
   - Conflict breakdown for each solution
   - Recommendations based on conflict severity
   - Trade-off analysis (scheduling rate vs. conflicts)

4. **API Endpoints**:
   - `/solve-multiple` - **MAIN ENDPOINT** for all solutions
   - `/solve-perfect` - Zero conflicts only
   - `/solve-best-effort` - Maximum scheduling rate

### **Expected Output Format:**

```json
{
  "success": true,
  "total_solutions": 5,
  "solutions": {
    "0": {
      /* Perfect solution */
    },
    "2": {
      /* 2-conflict solution */
    },
    "5": {
      /* 5-conflict solution */
    },
    "8": {
      /* 8-conflict solution */
    },
    "12": {
      /* Best effort solution */
    }
  },
  "decision_matrix": [
    {
      "conflict_level": 0,
      "scheduling_rate": 85,
      "conflict_breakdown": {
        "critical_conflicts": 0,
        "major_conflicts": 0,
        "minor_conflicts": 0
      },
      "recommendation": "🏆 IDEAL: Perfect solution",
      "solution_id": "solution_0_conflicts"
    }
    /* ... more options ... */
  ],
  "user_guidance": {
    "message": "Multiple solutions generated. Review decision matrix to choose best approach.",
    "next_steps": ["Review conflicts", "Choose priority", "Select solution"]
  }
}
```

**This multi-solution approach is ESSENTIAL and must be the primary focus of the implementation.**

---

_This specification provides everything needed to generate a robust, production-ready university timetabling CSP solver with proper constraint enforcement, final year student priority protection, and comprehensive multi-solution generation for user decision-making._
