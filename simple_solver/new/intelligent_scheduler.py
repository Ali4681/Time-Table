#!/usr/bin/env python3
"""
Intelligent Auto-Splitting Timetable Scheduler
==============================================

This enhanced scheduler automatically:
1. Splits large enrollment modules when no suitable rooms available
2. Uses smart branch notation (C1, C2... for theoretical, C11, C12... for practical)
3. Provides specific teacher availability recommendations for remaining conflicts
"""

import json
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict
import copy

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

@dataclass
class TeacherRecommendation:
    teacher_name: str
    teacher_id: str
    current_availability: int
    recommended_slots: List[Tuple[str, str]]
    modules_affected: List[str]
    priority: str

class IntelligentTimetableScheduler:
    def __init__(self, data_file_path=None, data_dict=None):
        """Initialize scheduler with data from file or dictionary"""
        if data_dict:
            self.data = copy.deepcopy(data_dict)  # Deep copy to avoid modifying original
        elif data_file_path:
            with open(data_file_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
        else:
            raise ValueError("Either data_file_path or data_dict must be provided")
        
        self.days = self.data['schedule_parameters']['days']
        self.time_slots = list(set(self.data['schedule_parameters']['time_slots']))
        self.time_slots.sort()
        
        # Create lookup dictionaries
        self.rooms = {room['room_id']: room for room in self.data['rooms']}
        self.teachers = {teacher['teacher_id']: teacher for teacher in self.data['teachers']}
        self.modules = {module['module_id']: module for module in self.data['modules']}
        
        # Track original modules before splitting
        self.original_modules = copy.deepcopy(self.modules)
        
        # Initialize schedule and conflicts
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        self.split_modules = []
        self.teacher_recommendations = []
        
        # Track assignments for conflict detection
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)

    def get_max_room_capacity(self, branch_type: str) -> int:
        """Get maximum room capacity for given branch type"""
        if branch_type == 'theoretical':
            suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'theoretical']
        elif branch_type == 'practical':
            suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'lab']
        else:
            return 0
        
        return max([r['capacity'] for r in suitable_rooms]) if suitable_rooms else 0

    def split_module_by_capacity(self, module: dict) -> List[dict]:
        """Split a module into smaller branches based on room capacity"""
        max_capacity = self.get_max_room_capacity(module['branch_type'])
        if max_capacity == 0 or module['enrollment'] <= max_capacity:
            return [module]  # No need to split
        
        # Calculate number of branches needed
        num_branches = math.ceil(module['enrollment'] / max_capacity)
        students_per_branch = math.ceil(module['enrollment'] / num_branches)
        
        split_modules = []
        parent_module_name = module['parent_module']
        
        # Determine branch numbering based on type
        if module['branch_type'] == 'theoretical':
            # Theoretical: C1, C2, C3, ...
            for i in range(num_branches):
                branch_id = f"C{i+1}"
                new_module = copy.deepcopy(module)
                new_module['module_id'] = f"{parent_module_name}_{branch_id}"
                new_module['module_name'] = f"{parent_module_name}_{branch_id}"
                new_module['module_code'] = f"{module['module_code'].split('_')[0]}_{branch_id}"
                new_module['enrollment'] = min(students_per_branch, module['enrollment'] - i * students_per_branch)
                new_module['original_module_id'] = module['module_id']
                new_module['is_split'] = True
                new_module['split_index'] = i + 1
                split_modules.append(new_module)
        
        elif module['branch_type'] == 'practical':
            # Practical: Find corresponding theoretical branch and number accordingly
            # If theoretical is C1, practical becomes C11, C12, C13...
            # If theoretical is C2, practical becomes C21, C22, C23...
            
            # Find the theoretical branch number from module_id
            original_id_parts = module['module_id'].split('_')
            if len(original_id_parts) >= 2 and original_id_parts[-1].startswith('C') and original_id_parts[-1].endswith('1'):
                # Extract theoretical branch number (e.g., C11 -> theoretical branch 1)
                theoretical_branch = 1  # Default to 1 if we can't determine
                try:
                    practical_code = original_id_parts[-1]  # e.g., "C11" 
                    if len(practical_code) >= 3:
                        theoretical_branch = int(practical_code[1])  # Extract the theoretical branch number
                except:
                    theoretical_branch = 1
            else:
                theoretical_branch = 1
            
            for i in range(num_branches):
                branch_id = f"C{theoretical_branch}{i+1}"
                new_module = copy.deepcopy(module)
                new_module['module_id'] = f"{parent_module_name}_{branch_id}"
                new_module['module_name'] = f"{parent_module_name}_{branch_id}"
                new_module['module_code'] = f"{module['module_code'].split('_')[0]}_{branch_id}"
                new_module['enrollment'] = min(students_per_branch, module['enrollment'] - i * students_per_branch)
                new_module['original_module_id'] = module['module_id']
                new_module['is_split'] = True
                new_module['split_index'] = i + 1
                split_modules.append(new_module)
        
        return split_modules

    def auto_split_oversized_modules(self):
        """Automatically split modules that exceed maximum room capacity"""
        print("\n🔄 Checking for oversized modules...")
        
        modules_to_split = []
        for module in self.data['modules']:
            if module['enrollment'] == 0:
                continue
                
            max_capacity = self.get_max_room_capacity(module['branch_type'])
            if module['enrollment'] > max_capacity:
                modules_to_split.append(module)
        
        if not modules_to_split:
            print("✅ No modules need splitting - all fit within room capacities")
            return
        
        print(f"📊 Found {len(modules_to_split)} oversized modules:")
        
        new_modules = []
        split_info = []
        
        for module in modules_to_split:
            max_capacity = self.get_max_room_capacity(module['branch_type'])
            num_branches = math.ceil(module['enrollment'] / max_capacity)
            
            print(f"  📐 {module['module_name']}: {module['enrollment']} students → {num_branches} branches (max capacity: {max_capacity})")
            
            split_modules = self.split_module_by_capacity(module)
            new_modules.extend(split_modules)
            
            split_info.append({
                'original': module,
                'split_modules': split_modules,
                'reason': f"Enrollment {module['enrollment']} > max capacity {max_capacity}"
            })
        
        # Update modules list - remove originals and add split versions
        remaining_modules = [m for m in self.data['modules'] 
                           if m not in modules_to_split]
        
        self.data['modules'] = remaining_modules + new_modules
        self.modules = {module['module_id']: module for module in self.data['modules']}
        self.split_modules = split_info
        
        print(f"✅ Successfully split into {len(new_modules)} new branches")

    def calculate_teacher_availability_score(self, teacher_id: str) -> int:
        """Calculate how many time slots a teacher is available"""
        teacher = self.teachers.get(teacher_id)
        if not teacher:
            return 0
        
        available_slots = 0
        for day in self.days:
            for time in self.time_slots:
                if teacher.get('availability', {}).get(day, {}).get(time, False):
                    available_slots += 1
        
        return available_slots

    def get_teacher_priority_score(self, teacher_id: str) -> float:
        """Get priority score for teacher (lower = higher priority)"""
        availability_count = self.calculate_teacher_availability_score(teacher_id)
        total_possible_slots = len(self.days) * len(self.time_slots)
        
        if availability_count == 0:
            return float('inf')  # Impossible to schedule
        
        return total_possible_slots / availability_count

    def is_teacher_available(self, teacher_id: str, day: str, time: str) -> bool:
        """Check if teacher is available at given day/time"""
        teacher = self.teachers.get(teacher_id)
        if not teacher:
            return False
        
        availability = teacher.get('availability', {})
        day_availability = availability.get(day, {})
        return day_availability.get(time, False)

    def is_room_suitable(self, room_id: str, module: dict) -> bool:
        """Check if room is suitable for the module type and capacity"""
        room = self.rooms.get(room_id)
        if not room:
            return False
        
        if room['capacity'] < module['enrollment']:
            return False
        
        if module['branch_type'] == 'practical' and room['type'] != 'lab':
            return False
        elif module['branch_type'] == 'theoretical' and room['type'] != 'theoretical':
            return False
        
        return True

    def is_slot_available(self, day: str, time: str, teacher_id: str, room_id: str) -> bool:
        """Check if both teacher and room are available at the given slot"""
        teacher_key = (day, time)
        room_key = (day, time)
        
        if teacher_key in self.teacher_schedule[teacher_id]:
            return False
        if room_key in self.room_schedule[room_id]:
            return False
        
        return True

    def find_available_slot(self, module: dict) -> Optional[Tuple[str, str, str]]:
        """Find an available (day, time, room) slot for the module"""
        teacher_id = module['teacher_id']
        suitable_rooms = [room_id for room_id, room in self.rooms.items() 
                         if self.is_room_suitable(room_id, module)]
        
        if not suitable_rooms:
            return None
        
        # Try to find a slot
        for day in self.days:
            for time in self.time_slots:
                if not self.is_teacher_available(teacher_id, day, time):
                    continue
                
                for room_id in suitable_rooms:
                    if self.is_slot_available(day, time, teacher_id, room_id):
                        return day, time, room_id
        
        return None

    def schedule_module(self, module: dict) -> bool:
        """Attempt to schedule a single module"""
        if module['enrollment'] == 0:
            return True
        
        slot = self.find_available_slot(module)
        if not slot:
            # Analyze the type of conflict
            suitable_rooms = [room_id for room_id, room in self.rooms.items() 
                             if self.is_room_suitable(room_id, module)]
            
            # Check if it's a capacity issue
            all_rooms_of_type = []
            if module['branch_type'] == 'theoretical':
                all_rooms_of_type = [r for r in self.data['rooms'] if r['type'] == 'theoretical']
            elif module['branch_type'] == 'practical':
                all_rooms_of_type = [r for r in self.data['rooms'] if r['type'] == 'lab']
            
            max_capacity = max([r['capacity'] for r in all_rooms_of_type]) if all_rooms_of_type else 0
            is_capacity_issue = module['enrollment'] > max_capacity
            
            # Get teacher availability info
            teacher_availability_score = self.calculate_teacher_availability_score(module['teacher_id'])
            available_times = []
            for day in self.days:
                for time in self.time_slots:
                    if self.is_teacher_available(module['teacher_id'], day, time):
                        available_times.append(f"{day} {time}")
            
            conflict = Conflict(
                type="capacity_conflict" if is_capacity_issue else "availability_conflict",
                description=f"Cannot schedule {module['module_name']} - {'room capacity' if is_capacity_issue else 'teacher availability'} issue",
                module_id=module['module_id'],
                details={
                    'teacher_name': module['teacher_name'],
                    'teacher_id': module['teacher_id'],
                    'teacher_total_availability': teacher_availability_score,
                    'teacher_available_times': available_times,
                    'enrollment': module['enrollment'],
                    'branch_type': module['branch_type'],
                    'suitable_rooms': [self.rooms[rid]['room_name'] for rid in suitable_rooms],
                    'max_room_capacity': max_capacity,
                    'is_capacity_issue': is_capacity_issue,
                    'is_availability_issue': not is_capacity_issue and teacher_availability_score > 0
                }
            )
            self.conflicts.append(conflict)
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

    def generate_teacher_recommendations(self):
        """Generate specific recommendations for teacher availability adjustments"""
        print("\n🎯 Generating Teacher Availability Recommendations...")
        
        # Analyze availability conflicts
        availability_conflicts = [c for c in self.conflicts 
                                if c.type == "availability_conflict"]
        
        if not availability_conflicts:
            print("✅ No teacher availability issues found!")
            return
        
        teacher_issues = defaultdict(list)
        for conflict in availability_conflicts:
            teacher_id = conflict.details['teacher_id']
            teacher_issues[teacher_id].append(conflict)
        
        recommendations = []
        
        for teacher_id, conflicts in teacher_issues.items():
            teacher = self.teachers[teacher_id]
            teacher_name = teacher['teacher_name']
            current_availability = self.calculate_teacher_availability_score(teacher_id)
            
            # Find completely free slots for this teacher
            free_slots = []
            for day in self.days:
                for time in self.time_slots:
                    if not self.is_teacher_available(teacher_id, day, time):
                        # This slot is currently unavailable - could be made available
                        # Check if making it available would help
                        free_slots.append((day, time))
            
            # Prioritize slots that would help the most
            recommended_slots = free_slots[:min(4, len(conflicts) + 1)]  # Recommend a few extra slots
            
            # Determine priority based on number of conflicts and current availability
            if current_availability == 0:
                priority = "CRITICAL"
            elif current_availability <= 2:
                priority = "HIGH"
            elif current_availability <= 4:
                priority = "MEDIUM"
            else:
                priority = "LOW"
            
            recommendation = TeacherRecommendation(
                teacher_name=teacher_name,
                teacher_id=teacher_id,
                current_availability=current_availability,
                recommended_slots=recommended_slots,
                modules_affected=[c.details.get('module_name', c.module_id) for c in conflicts],
                priority=priority
            )
            recommendations.append(recommendation)
        
        # Sort by priority
        priority_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        recommendations.sort(key=lambda x: priority_order.get(x.priority, 4))
        
        self.teacher_recommendations = recommendations
        
        # Print recommendations
        print(f"\n📋 TEACHER AVAILABILITY RECOMMENDATIONS:")
        print("=" * 80)
        
        for rec in recommendations:
            print(f"\n🎓 Teacher: {rec.teacher_name}")
            print(f"   Priority: {rec.priority}")
            print(f"   Current Availability: {rec.current_availability}/{len(self.days) * len(self.time_slots)} slots")
            print(f"   Modules Affected: {len(rec.modules_affected)}")
            
            if rec.recommended_slots:
                print(f"   📅 Recommended Additional Slots:")
                for day, time in rec.recommended_slots:
                    print(f"      - {day} at {time}")
                    
                print(f"   💡 JSON Update:")
                print(f"      Add to teacher '{rec.teacher_name}' availability:")
                for day, time in rec.recommended_slots[:2]:  # Show first 2 as example
                    print(f'      "{day}": {{"{time}": true}}')
            
            print(f"   📚 Will resolve modules: {', '.join(rec.modules_affected[:3])}")
            if len(rec.modules_affected) > 3:
                print(f"      ... and {len(rec.modules_affected) - 3} more")

    def create_intelligent_schedule(self, show_progress=True):
        """Create schedule with intelligent auto-splitting and recommendations"""
        print("🧠 Starting Intelligent Scheduling Process...")
        
        # Step 1: Auto-split oversized modules
        self.auto_split_oversized_modules()
        
        # Step 2: Create initial schedule with priority algorithm
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)
        
        # Get modules with enrollment > 0
        active_modules = [m for m in self.data['modules'] if m['enrollment'] > 0]
        
        # Sort by teacher constraint level (most constrained first)
        active_modules.sort(key=lambda x: (
            self.get_teacher_priority_score(x['teacher_id']),
            -x['enrollment']
        ))
        
        if show_progress:
            print(f"\n⚡ Scheduling {len(active_modules)} modules (including split branches)...")
        
        # Schedule modules
        for i, module in enumerate(active_modules):
            success = self.schedule_module(module)
            if show_progress and (i + 1) % 5 == 0:
                print(f"  📊 Processed {i + 1}/{len(active_modules)} modules...")
        
        # Step 3: Generate recommendations for remaining conflicts
        if self.conflicts:
            self.generate_teacher_recommendations()
        
        return len(self.conflicts) == 0

    def print_intelligent_summary(self):
        """Print comprehensive summary including splits and recommendations"""
        total_original_modules = len([m for m in self.original_modules.values() if m['enrollment'] > 0])
        total_current_modules = len([m for m in self.data['modules'] if m['enrollment'] > 0])
        scheduled_count = len(self.schedule)
        conflict_count = len(self.conflicts)
        
        print(f"\n" + "="*60)
        print(f"🧠 INTELLIGENT SCHEDULING SUMMARY")
        print(f"="*60)
        
        # Module splitting summary
        if self.split_modules:
            print(f"\n📐 MODULE SPLITTING RESULTS:")
            print(f"   Original modules: {total_original_modules}")
            print(f"   Modules after splitting: {total_current_modules}")
            print(f"   Modules split: {len(self.split_modules)}")
            
            for split_info in self.split_modules:
                original = split_info['original']
                splits = split_info['split_modules']
                print(f"   📚 {original['module_name']}: {original['enrollment']} → {len(splits)} branches")
                for split_module in splits:
                    print(f"      └─ {split_module['module_name']}: {split_module['enrollment']} students")
        
        # Scheduling results
        print(f"\n📊 SCHEDULING RESULTS:")
        print(f"   Total modules to schedule: {total_current_modules}")
        print(f"   Successfully scheduled: {scheduled_count}")
        print(f"   Remaining conflicts: {conflict_count}")
        if total_current_modules > 0:
            success_rate = (scheduled_count / total_current_modules) * 100
            print(f"   Success rate: {success_rate:.1f}%")
        
        # Conflict analysis
        if self.conflicts:
            capacity_conflicts = len([c for c in self.conflicts if c.type == "capacity_conflict"])
            availability_conflicts = len([c for c in self.conflicts if c.type == "availability_conflict"])
            
            print(f"\n⚠️  CONFLICT BREAKDOWN:")
            if capacity_conflicts > 0:
                print(f"   🏢 Room capacity issues: {capacity_conflicts}")
            if availability_conflicts > 0:
                print(f"   👨‍🏫 Teacher availability issues: {availability_conflicts}")
        
        # Recommendations summary
        if self.teacher_recommendations:
            critical = len([r for r in self.teacher_recommendations if r.priority == "CRITICAL"])
            high = len([r for r in self.teacher_recommendations if r.priority == "HIGH"])
            
            print(f"\n💡 RECOMMENDATIONS GENERATED:")
            print(f"   Teachers needing urgent attention: {critical + high}")
            if critical > 0:
                print(f"   🔴 Critical priority teachers: {critical}")
            if high > 0:
                print(f"   🟡 High priority teachers: {high}")

    def print_detailed_schedule_with_splits(self):
        """Print detailed schedule highlighting split modules"""
        if not self.schedule:
            print("\n=== NO SCHEDULE CREATED ===")
            return
            
        schedule_by_day = defaultdict(list)
        for slot in self.schedule:
            schedule_by_day[slot.day].append(slot)
        
        # Sort by time within each day
        for day in schedule_by_day:
            schedule_by_day[day].sort(key=lambda x: x.time)
        
        print("\n" + "="*120)
        print("📅 DETAILED SCHEDULE (with split modules highlighted)")
        print("="*120)
        
        for day in self.days:
            if day in schedule_by_day:
                print(f"\n{day.upper()}:")
                print("-" * 120)
                print(f"{'Time':<8} | {'Room':<15} | {'Module':<40} | {'Teacher':<20} | {'Type':<12} | {'Students':<8} | {'Split'}")
                print("-" * 120)
                for slot in schedule_by_day[day]:
                    split_indicator = "🔀 YES" if slot.is_split_module else "     "
                    print(f"{slot.time:<8} | {slot.room_name:<15} | {slot.module_name:<40} | {slot.teacher_name:<20} | {slot.branch_type:<12} | {slot.enrollment:<8} | {split_indicator}")
            else:
                print(f"\n{day.upper()}: No classes scheduled")

    def export_intelligent_results(self) -> dict:
        """Export complete results including splits and recommendations"""
        base_results = {
            'schedule': [
                {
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
                } for slot in self.schedule
            ],
            'conflicts': [
                {
                    'type': conflict.type,
                    'description': conflict.description,
                    'module_id': conflict.module_id,
                    'day': conflict.day,
                    'time': conflict.time,
                    'details': conflict.details
                } for conflict in self.conflicts
            ],
            'split_modules': [
                {
                    'original_module': {
                        'module_id': info['original']['module_id'],
                        'module_name': info['original']['module_name'],
                        'enrollment': info['original']['enrollment']
                    },
                    'split_branches': [
                        {
                            'module_id': split_mod['module_id'],
                            'module_name': split_mod['module_name'],
                            'enrollment': split_mod['enrollment']
                        } for split_mod in info['split_modules']
                    ],
                    'reason': info['reason']
                } for info in self.split_modules
            ],
            'teacher_recommendations': [
                {
                    'teacher_name': rec.teacher_name,
                    'teacher_id': rec.teacher_id,
                    'priority': rec.priority,
                    'current_availability': rec.current_availability,
                    'total_possible_slots': len(self.days) * len(self.time_slots),
                    'recommended_slots': [{'day': day, 'time': time} for day, time in rec.recommended_slots],
                    'modules_affected': rec.modules_affected
                } for rec in self.teacher_recommendations
            ],
            'summary': {
                'original_modules': len([m for m in self.original_modules.values() if m['enrollment'] > 0]),
                'final_modules': len([m for m in self.data['modules'] if m['enrollment'] > 0]),
                'scheduled_modules': len(self.schedule),
                'conflicts': len(self.conflicts),
                'modules_split': len(self.split_modules),
                'success_rate': (len(self.schedule) / len([m for m in self.data['modules'] if m['enrollment'] > 0])) * 100 if self.data['modules'] else 0
            }
        }
        
        return base_results


# Test function for the intelligent scheduler
def test_intelligent_scheduler(data_dict):
    """Test the intelligent auto-splitting scheduler"""
    print("🧠 Intelligent Auto-Splitting Scheduler Test")
    print("=" * 60)
    
    try:
        # Create intelligent scheduler
        scheduler = IntelligentTimetableScheduler(data_dict=data_dict)
        
        # Run intelligent scheduling
        success = scheduler.create_intelligent_schedule()
        
        # Show comprehensive results
        scheduler.print_intelligent_summary()
        scheduler.print_detailed_schedule_with_splits()
        
        # Export results
        results = scheduler.export_intelligent_results()
        with open('intelligent_results.json', 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"\n📄 Intelligent results saved to 'intelligent_results.json'")
        
        if success:
            print("\n🎉 SUCCESS: All modules scheduled successfully!")
        else:
            print(f"\n📝 PARTIAL SUCCESS: {len(scheduler.schedule)} modules scheduled, {len(scheduler.conflicts)} conflicts remain")
            print("📋 Check the teacher recommendations above to resolve remaining conflicts.")
            
        return scheduler, results
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return None, None

if __name__ == "__main__":
    print("Intelligent Auto-Splitting Timetable Scheduler")
    print("Use: from intelligent_scheduler import test_intelligent_scheduler")
    print("     test_intelligent_scheduler(your_data)")