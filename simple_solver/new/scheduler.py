#!/usr/bin/env python3
"""
Complete Academic Timetable Scheduler
=====================================

This script provides a comprehensive solution for scheduling academic timetables
with constraint validation and conflict resolution suggestions.

Usage:
    python scheduler.py --data schedule_data.json

or programmatically:
    from scheduler import TimetableScheduler
    scheduler = TimetableScheduler(data_dict=your_data)
    success = scheduler.create_schedule()
"""

import json
import argparse
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict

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

@dataclass
class Conflict:
    type: str
    description: str
    module_id: str
    day: str = None
    time: str = None
    details: dict = None

class TimetableScheduler:
    def __init__(self, data_file_path=None, data_dict=None):
        """Initialize scheduler with data from file or dictionary"""
        if data_dict:
            self.data = data_dict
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
        
        # Initialize schedule and conflicts
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        
        # Track assignments for conflict detection
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)

    def analyze_data(self):
        """Analyze the input data for potential issues"""
        print("=== DATA ANALYSIS ===")
        
        # Basic statistics
        active_modules = [m for m in self.data['modules'] if m['enrollment'] > 0]
        theoretical_modules = [m for m in active_modules if m['branch_type'] == 'theoretical']
        practical_modules = [m for m in active_modules if m['branch_type'] == 'practical']
        
        print(f"Total modules: {len(self.data['modules'])}")
        print(f"Active modules (enrollment > 0): {len(active_modules)}")
        print(f"  - Theoretical: {len(theoretical_modules)}")
        print(f"  - Practical: {len(practical_modules)}")
        
        # Room analysis
        theoretical_rooms = [r for r in self.data['rooms'] if r['type'] == 'theoretical']
        lab_rooms = [r for r in self.data['rooms'] if r['type'] == 'lab']
        
        print(f"\nRooms:")
        print(f"  - Theoretical: {len(theoretical_rooms)} (capacity: {sum(r['capacity'] for r in theoretical_rooms)})")
        print(f"  - Labs: {len(lab_rooms)} (capacity: {sum(r['capacity'] for r in lab_rooms)})")
        
        # Teacher availability analysis
        total_slots = len(self.days) * len(self.time_slots)
        teacher_availability = {}
        
        for teacher in self.data['teachers']:
            available_slots = 0
            for day in self.days:
                for time in self.time_slots:
                    if teacher.get('availability', {}).get(day, {}).get(time, False):
                        available_slots += 1
            
            availability_pct = (available_slots / total_slots) * 100
            teacher_availability[teacher['teacher_name']] = {
                'available_slots': available_slots,
                'percentage': availability_pct
            }
        
        # Show teachers with limited availability
        limited_availability = {name: data for name, data in teacher_availability.items() 
                              if data['percentage'] < 25}
        
        if limited_availability:
            print(f"\nTeachers with limited availability (<25%):")
            for name, data in limited_availability.items():
                print(f"  - {name}: {data['available_slots']}/{total_slots} slots ({data['percentage']:.1f}%)")
        
        # Capacity vs enrollment analysis
        print(f"\nCapacity Analysis:")
        for module in active_modules:
            # Find suitable rooms based on module type
            if module['branch_type'] == 'theoretical':
                suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'theoretical']
            elif module['branch_type'] == 'practical':
                suitable_rooms = [r for r in self.data['rooms'] if r['type'] == 'lab']
            else:
                suitable_rooms = []
            
            # Filter by capacity
            suitable_rooms = [r for r in suitable_rooms if r['capacity'] >= module['enrollment']]
            
            if not suitable_rooms:
                print(f"  ⚠️  {module['module_name']}: No suitable rooms (enrollment: {module['enrollment']})")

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
        
        # Check capacity
        if room['capacity'] < module['enrollment']:
            return False
        
        # Check room type compatibility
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
            # Create detailed conflict information
            teacher = self.teachers.get(module['teacher_id'], {})
            suitable_rooms = [room_id for room_id, room in self.rooms.items() 
                             if self.is_room_suitable(room_id, module)]
            
            # Find teacher's available times
            available_times = []
            for day in self.days:
                for time in self.time_slots:
                    if self.is_teacher_available(module['teacher_id'], day, time):
                        available_times.append(f"{day} {time}")
            
            conflict = Conflict(
                type="scheduling_conflict",
                description=f"Cannot schedule {module['module_name']} - no available slot",
                module_id=module['module_id'],
                details={
                    'teacher_name': module['teacher_name'],
                    'teacher_available_times': available_times,
                    'enrollment': module['enrollment'],
                    'branch_type': module['branch_type'],
                    'suitable_rooms': [self.rooms[rid]['room_name'] for rid in suitable_rooms],
                    'room_count': len(suitable_rooms)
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
            branch_type=module['branch_type']
        )
        
        self.schedule.append(schedule_slot)
        self.scheduled_modules.add(module['module_id'])
        
        # Update tracking
        self.teacher_schedule[module['teacher_id']].add((day, time))
        self.room_schedule[room_id].add((day, time))
        
        return True

    def create_schedule(self, prioritize_by_enrollment=True, show_progress=True):
        """Create the complete schedule"""
        # Reset schedule and conflicts
        self.schedule = []
        self.conflicts = []
        self.scheduled_modules = set()
        self.teacher_schedule = defaultdict(set)
        self.room_schedule = defaultdict(set)
        
        # Get modules with enrollment > 0
        active_modules = [m for m in self.data['modules'] if m['enrollment'] > 0]
        
        if prioritize_by_enrollment:
            active_modules.sort(key=lambda x: x['enrollment'], reverse=True)
        
        if show_progress:
            print(f"\nScheduling {len(active_modules)} active modules...")
        
        # Schedule modules
        for i, module in enumerate(active_modules):
            success = self.schedule_module(module)
            if show_progress and (i + 1) % 5 == 0:
                print(f"  Processed {i + 1}/{len(active_modules)} modules...")
        
        # Validate theoretical-practical pairing
        self.validate_practical_theoretical_pairing()
        
        return len(self.conflicts) == 0

    def validate_practical_theoretical_pairing(self):
        """Validate that each theoretical module has its practical counterpart scheduled"""
        # Group modules by parent_module
        module_groups = defaultdict(list)
        for module in self.data['modules']:
            if module['enrollment'] > 0:
                module_groups[module['parent_module']].append(module)
        
        for parent_module, modules in module_groups.items():
            theoretical = [m for m in modules if m['branch_type'] == 'theoretical']
            practical = [m for m in modules if m['branch_type'] == 'practical']
            
            if len(theoretical) > 0 and len(practical) > 0:
                theo_scheduled = any(m['module_id'] in self.scheduled_modules for m in theoretical)
                prac_scheduled = any(m['module_id'] in self.scheduled_modules for m in practical)
                
                if theo_scheduled and not prac_scheduled:
                    conflict = Conflict(
                        type="pairing_conflict",
                        description=f"Theoretical module '{parent_module}' scheduled but practical is not",
                        module_id=f"{parent_module}_pairing"
                    )
                    self.conflicts.append(conflict)
                elif prac_scheduled and not theo_scheduled:
                    conflict = Conflict(
                        type="pairing_conflict",
                        description=f"Practical module '{parent_module}' scheduled but theoretical is not",
                        module_id=f"{parent_module}_pairing"
                    )
                    self.conflicts.append(conflict)

    def print_schedule_summary(self):
        """Print a summary of the scheduling results"""
        total_modules = len([m for m in self.data['modules'] if m['enrollment'] > 0])
        scheduled_count = len(self.schedule)
        conflict_count = len(self.conflicts)
        
        print(f"\n=== SCHEDULING SUMMARY ===")
        print(f"Total active modules: {total_modules}")
        print(f"Successfully scheduled: {scheduled_count}")
        print(f"Conflicts/Unscheduled: {conflict_count}")
        if total_modules > 0:
            print(f"Success rate: {(scheduled_count/total_modules)*100:.1f}%")
        
        if self.conflicts:
            print(f"\n=== CONFLICTS ({len(self.conflicts)}) ===")
            for i, conflict in enumerate(self.conflicts, 1):
                print(f"\n{i}. {conflict.type.upper()}: {conflict.description}")
                if conflict.details:
                    for key, value in conflict.details.items():
                        if isinstance(value, list) and len(value) > 5:
                            print(f"   - {key}: {len(value)} items")
                        else:
                            print(f"   - {key}: {value}")

    def print_detailed_schedule(self):
        """Print detailed schedule by day"""
        if not self.schedule:
            print("\n=== NO SCHEDULE CREATED ===")
            return
            
        schedule_by_day = defaultdict(list)
        for slot in self.schedule:
            schedule_by_day[slot.day].append(slot)
        
        # Sort by time within each day
        for day in schedule_by_day:
            schedule_by_day[day].sort(key=lambda x: x.time)
        
        print("\n=== DETAILED SCHEDULE ===")
        for day in self.days:
            if day in schedule_by_day:
                print(f"\n{day.upper()}:")
                print("-" * 100)
                print(f"{'Time':<8} | {'Room':<15} | {'Module':<35} | {'Teacher':<20} | {'Type':<12} | {'Students'}")
                print("-" * 100)
                for slot in schedule_by_day[day]:
                    print(f"{slot.time:<8} | {slot.room_name:<15} | {slot.module_name:<35} | {slot.teacher_name:<20} | {slot.branch_type:<12} | {slot.enrollment}")
            else:
                print(f"\n{day.upper()}: No classes scheduled")

    def export_schedule_to_dict(self) -> dict:
        """Export complete schedule and conflicts to dictionary"""
        return {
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
                    'branch_type': slot.branch_type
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
            'summary': {
                'total_active_modules': len([m for m in self.data['modules'] if m['enrollment'] > 0]),
                'scheduled_modules': len(self.schedule),
                'conflicts': len(self.conflicts),
                'success_rate': (len(self.schedule) / len([m for m in self.data['modules'] if m['enrollment'] > 0])) * 100 if self.data['modules'] else 0
            }
        }

def main():
    """Main function for command-line usage"""
    parser = argparse.ArgumentParser(description='Academic Timetable Scheduler')
    parser.add_argument('--data', required=True, help='Path to JSON data file')
    parser.add_argument('--output', help='Path to output JSON file (optional)')
    parser.add_argument('--analyze', action='store_true', help='Analyze data before scheduling')
    
    args = parser.parse_args()
    
    try:
        # Create scheduler
        scheduler = TimetableScheduler(data_file_path=args.data)
        
        if args.analyze:
            scheduler.analyze_data()
        
        # Create schedule
        print("Creating schedule...")
        success = scheduler.create_schedule()
        
        # Display results
        scheduler.print_schedule_summary()
        scheduler.print_detailed_schedule()
        
        # Export results
        results = scheduler.export_schedule_to_dict()
        
        output_file = args.output or 'schedule_results.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"\nResults exported to: {output_file}")
        
        if success:
            print("✅ Schedule created successfully!")
        else:
            print("⚠️  Schedule created with conflicts. Review conflicts and adjust data as needed.")
            
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())