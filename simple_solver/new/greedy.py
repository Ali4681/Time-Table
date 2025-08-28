import json
import uuid
from collections import defaultdict

def load_data(json_data):
    """Parse JSON data into usable structures."""
    return json_data['schedule_parameters'], json_data['rooms'], json_data['teachers'], json_data['students'], json_data['modules']

def is_room_suitable(room, module, enrollment):
    """Check if a room is suitable for a module based on type and capacity."""
    return room['type'] == module['branch_type'] and room['capacity'] >= enrollment

def is_teacher_available(teacher, day, time_slot):
    """Check if a teacher is available for a given day and time slot."""
    return teacher['availability'].get(day, {}).get(time_slot, False)

def schedule_timetable(data):
    schedule_params, rooms, teachers, students, modules = load_data(data)
    days = schedule_params['days']
    time_slots = sorted(list(set(schedule_params['time_slots'])))  # Unique time slots
    timetable = defaultdict(list)  # { (day, time_slot): [sessions] }
    conflicts = []  # List of conflict messages
    unscheduled = []  # List of unscheduled modules

    # Filter modules for year 5 with non-zero enrollment
    year5_modules = [m for m in modules if 5 in m['year_groups'] and m['enrollment'] > 0]

    # Track booked teachers and rooms
    booked_teachers = defaultdict(set)  # { (day, time_slot): set(teacher_ids) }
    booked_rooms = defaultdict(set)  # { (day, time_slot): set(room_ids) }

    for module in year5_modules:
        module_id = module['module_id']
        teacher_id = module['teacher_id']
        doctor_id = module['doctor_id']
        enrollment = module['enrollment']
        branch_type = module['branch_type']
        
        # Find the teacher
        teacher = next((t for t in teachers if t['teacher_id'] == teacher_id), None)
        if not teacher:
            conflicts.append(f"Module {module_id}: Teacher {teacher_id} not found.")
            unscheduled.append(module_id)
            continue

        scheduled = False
        for day in days:
            for time_slot in time_slots:
                # Check teacher availability
                if not is_teacher_available(teacher, day, time_slot):
                    continue

                # Check if teacher is already booked
                if teacher_id in booked_teachers[(day, time_slot)] or doctor_id in booked_teachers[(day, time_slot)]:
                    conflicts.append(f"Module {module_id}: Teacher {teacher['teacher_name']} (ID: {teacher_id}) or Doctor (ID: {doctor_id}) already booked on {day} at {time_slot}.")
                    continue

                # Find a suitable room
                for room in rooms:
                    if room['room_id'] in booked_rooms[(day, time_slot)]:
                        continue
                    if is_room_suitable(room, module, enrollment):
                        # Schedule the session
                        session = {
                            'module_id': module_id,
                            'module_name': module['module_name'],
                            'teacher_name': teacher['teacher_name'],
                            'room_name': room['room_name'],
                            'day': day,
                            'time_slot': time_slot,
                            'branch_type': branch_type
                        }
                        timetable[(day, time_slot)].append(session)
                        booked_teachers[(day, time_slot)].add(teacher_id)
                        booked_teachers[(day, time_slot)].add(doctor_id)
                        booked_rooms[(day, time_slot)].add(room['room_id'])
                        scheduled = True
                        break
                if scheduled:
                    break
            if scheduled:
                break
        if not scheduled:
            unscheduled.append(module_id)
            conflicts.append(f"Module {module_id}: Could not find a suitable time slot or room.")

    return timetable, conflicts, unscheduled

def format_timetable(timetable):
    """Format the timetable for output."""
    output = []
    for (day, time_slot), sessions in sorted(timetable.items()):
        for session in sessions:
            output.append(f"{day} {time_slot}: {session['module_name']} ({session['branch_type']}) in {session['room_name']} by {session['teacher_name']}")
    return "\n".join(output) if output else "No sessions scheduled."

def format_conflicts(conflicts, unscheduled):
    """Format the conflicts and unscheduled modules for output."""
    output = []
    if conflicts:
        output.append("Conflicts:")
        output.extend(conflicts)
    if unscheduled:
        output.append("\nUnscheduled Modules:")
        output.extend(unscheduled)
    return "\n".join(output) if output else "No conflicts or unscheduled modules."

# Example usage with the provided JSON data
# Assuming `data` is the JSON object provided
data = {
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
timetable, conflicts, unscheduled = schedule_timetable(data)
print("Timetable:")
print(format_timetable(timetable))
print("\nConflicts and Unscheduled:")
print(format_conflicts(conflicts, unscheduled))