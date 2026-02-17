import pandas as pd
import random
import copy
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import defaultdict, Counter
import math
import os
import io
import base64
import time




class Session:
    def __init__(self, session_id, course_name, teacher_name, section_id, duration, is_lab):
        self.session_id = session_id
        self.course_name = course_name
        self.teacher_name = teacher_name
        self.section_id = section_id
        self.duration = duration   
        
        self.slots_needed = math.ceil(duration / 30)
        
        if isinstance(is_lab, str):
            self.is_lab = is_lab.upper() in ["TRUE", "T", "YES", "Y", "1", "LAB"]
        elif isinstance(is_lab, bool):
            self.is_lab = is_lab
        elif isinstance(is_lab, (int, float)):
            self.is_lab = bool(is_lab)
        else:
            self.is_lab = False

    def key(self):
        return f"{self.session_id}_{self.section_id}"
    
    def __repr__(self):
        return f"Session({self.session_id}, {self.course_name}, Slots:{self.slots_needed})"






def load_sessions_from_csv(file):
    """Fast session loading with validation"""
    df = pd.read_csv(file)
    sessions = []
    
    for _, r in df.iterrows():
        sessions.append(
            Session(
                r.session_id,
                r.course_name,
                r.teacher_name,
                r.section_id,
                r.duration,
                r.is_lab
            )
        )
    
    print(f"✓ Loaded {len(sessions)} sessions")
    labs = sum(1 for s in sessions if s.is_lab)
    print(f"  → Labs: {labs}, Lectures: {len(sessions)-labs}")
    print(f"  → Total duration: {sum(s.duration for s in sessions)} minutes")
    
    return sessions

def slots_required(duration_minutes):
    """Fast slot calculation"""
    return math.ceil(duration_minutes / 30)

def load_rooms_from_csv(file):
    """Fast room loading with validation"""
    df = pd.read_csv(file)
    
    column_map = {}
    for col in df.columns:
        col_lower = str(col).lower()
        if 'room' in col_lower and ('id' in col_lower or 'no' in col_lower):
            column_map[col] = 'room_id'
        elif 'type' in col_lower:
            column_map[col] = 'type'
    
    if column_map:
        df = df.rename(columns=column_map)
    
    if 'room_id' not in df.columns:
        df['room_id'] = df.iloc[:, 0]
    
    if 'type' not in df.columns:
        df['type'] = 'LECTURE'
    
    df['type'] = df['type'].astype(str).str.strip().str.upper()
    
    if 'capacity' not in df.columns:
        df['capacity'] = 50
    
    print(f"✓ Loaded {len(df)} rooms")
    labs = len(df[df['type'] == 'LAB'])
    lectures = len(df[df['type'] == 'LECTURE'])
    print(f"  → Lab rooms: {labs}, Lecture rooms: {lectures}")
    
    return df

def build_timeslots_enhanced():
    """Create 30-minute slots from 8:00 to 17:00 (FAST)"""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    slots = []
    ts_id = 1
    
    for day in days:
        hour = 8
        minute = 0
        
        while hour < 17 or (hour == 17 and minute == 0):
            start_time = f"{hour:02d}:{minute:02d}"
            
            minute += 30
            if minute == 60:
                minute = 0
                hour += 1
            
            end_time = f"{hour:02d}:{minute:02d}"
            
            if hour == 17 and minute == 0:
                break
            
            slots.append({
                "id": ts_id,
                "day": day,
                "start_time": start_time,
                "end_time": end_time,
                "is_break": False
            })
            ts_id += 1
    
    df = pd.DataFrame(slots)
    print(f"Created {len(df)} time slots (8:00-17:00, 30-min intervals)")
    return df





class Chromosome:
    def __init__(self, sessions, timeslots, rooms):
        self.sessions = sessions
        self.timeslots = timeslots
        self.rooms = rooms
        self.assignments = {}
        self.fitness = 0
        self.penalty_info = {}
        self._better_initialize()  
    
    def _better_initialize(self):
        """Better initialization for LARGE problems"""
        sessions_by_teacher = defaultdict(list)
        sessions_by_section = defaultdict(list)
        
        for session in self.sessions:
            sessions_by_teacher[session.teacher_name].append(session)
            sessions_by_section[session.section_id].append(session)
        
        lab_rooms = self.rooms[self.rooms['type'] == 'LAB']['room_id'].tolist()
        lecture_rooms = self.rooms[self.rooms['type'] == 'LECTURE']['room_id'].tolist()
        
        if not lab_rooms:
            lab_rooms = self.rooms['room_id'].tolist()
        if not lecture_rooms:
            lecture_rooms = self.rooms['room_id'].tolist()
        
        days = self.timeslots["day"].unique()
        slots_by_day = {}
        for day in days:
            day_slots = self.timeslots[self.timeslots["day"] == day]
            slots_by_day[day] = day_slots["id"].tolist()
        
        teacher_occupied = defaultdict(set)
        section_occupied = defaultdict(set)
        room_occupied = defaultdict(set)
        
        teachers_sorted = sorted(sessions_by_teacher.items(), 
                                key=lambda x: len(x[1]), 
                                reverse=True)
        
        for teacher_name, teacher_sessions in teachers_sorted:
            teacher_sessions.sort(key=lambda x: x.slots_needed, reverse=True)
            
            for session in teacher_sessions:
                session_key = session.key()
                room_pool = lab_rooms if session.is_lab else lecture_rooms
                
                placed = False
                
                for day in days:
                    day_slots = slots_by_day[day]
                    if len(day_slots) < session.slots_needed:
                        continue
                    
                    for start_idx in range(0, len(day_slots) - session.slots_needed + 1, 1):
                        start_slot = day_slots[start_idx]
                        session_slots = list(range(start_slot, start_slot + session.slots_needed))
                        
                        for room_id in room_pool:
                            teacher_conflict = any(slot in teacher_occupied[session.teacher_name] 
                                                 for slot in session_slots)
                            section_conflict = any(slot in section_occupied[session.section_id] 
                                                 for slot in session_slots)
                            room_conflict = any(slot in room_occupied[room_id] 
                                              for slot in session_slots)
                            
                            if not (teacher_conflict or section_conflict or room_conflict):
                                self.assignments[session_key] = (start_slot, room_id)
                                teacher_occupied[session.teacher_name].update(session_slots)
                                section_occupied[session.section_id].update(session_slots)
                                room_occupied[room_id].update(session_slots)
                                placed = True
                                break
                        
                        if placed:
                            break
                    
                    if placed:
                        break
                
                if not placed:
                    best_day = None
                    best_slots = []
                    best_room = None
                    min_conflicts = float('inf')
                    
                    for day in days:
                        day_slots = slots_by_day[day]
                        if len(day_slots) < session.slots_needed:
                            continue
                        
                        for start_idx in range(0, len(day_slots) - session.slots_needed + 1, 1):
                            start_slot = day_slots[start_idx]
                            session_slots = list(range(start_slot, start_slot + session.slots_needed))
                            
                            for room_id in room_pool:
                                teacher_conflicts = sum(1 for slot in session_slots 
                                                      if slot in teacher_occupied[session.teacher_name])
                                section_conflicts = sum(1 for slot in session_slots 
                                                      if slot in section_occupied[session.section_id])
                                room_conflicts = sum(1 for slot in session_slots 
                                                   if slot in room_occupied[room_id])
                                
                                total_conflicts = teacher_conflicts + section_conflicts + room_conflicts
                                
                                if total_conflicts < min_conflicts:
                                    min_conflicts = total_conflicts
                                    best_day = day
                                    best_slots = session_slots
                                    best_room = room_id
                    
                    if best_day is not None:
                        start_slot = best_slots[0]
                        self.assignments[session_key] = (start_slot, best_room)
                        teacher_occupied[session.teacher_name].update(best_slots)
                        section_occupied[session.section_id].update(best_slots)
                        room_occupied[best_room].update(best_slots)
    
    def copy(self):
        """Create a copy of the chromosome"""
        new_chrom = Chromosome(self.sessions, self.timeslots, self.rooms)
        new_chrom.assignments = self.assignments.copy()
        new_chrom.fitness = self.fitness
        new_chrom.penalty_info = self.penalty_info.copy()
        return new_chrom






class FitnessCalculator:
    """Optimized fitness for speed and quality - UPDATED FOR LARGE PROBLEMS"""
    
    PENALTY_WEIGHTS = {
        'teacher_conflict': 50,      
        'section_conflict': 50,       
        'room_conflict': 30,         
        'room_type_mismatch': 100,   
        'unassigned_session': 10,    
        'teacher_overload': 5,       
        'room_overutilization': 3,   
        'bad_time_preference': 1,    
    }
    
    @staticmethod
    def calculate(chromosome):
        """FAST fitness calculation for LARGE problems"""
        sessions = chromosome.sessions
        timeslots = chromosome.timeslots
        rooms = chromosome.rooms
        
        timeslot_map = {row['id']: row for _, row in timeslots.iterrows()}
        room_type_map = {row['room_id']: row['type'] for _, row in rooms.iterrows()}
        
        teacher_slots = defaultdict(set)
        section_slots = defaultdict(set)
        room_slots = defaultdict(set)
        
        total_penalty = 0
        assigned_count = 0
        
        penalty_details = {
            'teacher_conflicts': 0,
            'section_conflicts': 0,
            'room_conflicts': 0,
            'room_type_mismatches': 0,
            'unassigned_sessions': 0,
        }
        
        for session in sessions:
            session_key = session.key()
            
            if session_key not in chromosome.assignments:
                total_penalty += FitnessCalculator.PENALTY_WEIGHTS['unassigned_session']
                penalty_details['unassigned_sessions'] += 1
                continue
            
            assigned_count += 1
            start_slot, room_id = chromosome.assignments[session_key]
            
            session_slots = list(range(start_slot, start_slot + session.slots_needed))
            
            if not all(slot_id in timeslot_map for slot_id in session_slots):
                total_penalty += 5  
                continue
            
            first_slot_info = timeslot_map[start_slot]
            day = first_slot_info['day']
            
            if room_id in room_type_map:
                room_type = room_type_map[room_id]
                if (session.is_lab and room_type != 'LAB') or (not session.is_lab and room_type != 'LECTURE'):
                    total_penalty += FitnessCalculator.PENALTY_WEIGHTS['room_type_mismatch']
                    penalty_details['room_type_mismatches'] += 1
            
            teacher_conflict = False
            section_conflict = False
            room_conflict = False
            
            for slot_id in session_slots:
                if slot_id in teacher_slots[session.teacher_name]:
                    teacher_conflict = True
                
                if slot_id in section_slots[session.section_id]:
                    section_conflict = True
                
                if slot_id in room_slots[room_id]:
                    room_conflict = True
            
            if teacher_conflict:
                total_penalty += FitnessCalculator.PENALTY_WEIGHTS['teacher_conflict']
                penalty_details['teacher_conflicts'] += 1
            
            if section_conflict:
                total_penalty += FitnessCalculator.PENALTY_WEIGHTS['section_conflict']
                penalty_details['section_conflicts'] += 1
            
            if room_conflict:
                total_penalty += FitnessCalculator.PENALTY_WEIGHTS['room_conflict']
                penalty_details['room_conflicts'] += 1
            
            if not (teacher_conflict or section_conflict or room_conflict):
                teacher_slots[session.teacher_name].update(session_slots)
                section_slots[session.section_id].update(session_slots)
                room_slots[room_id].update(session_slots)
        
        if total_penalty == 0:
            fitness = 1.0
        else:
            fitness = 1.0 / (1.0 + (total_penalty / 10000))
        
        completion_bonus = (assigned_count / len(sessions)) * 0.05
        fitness = min(1.0, fitness + completion_bonus)
        
        chromosome.penalty_info = {
            'fitness': fitness,
            'total_penalty': total_penalty,
            'assigned_sessions': assigned_count,
            'total_sessions': len(sessions),
            'completion_rate': assigned_count / len(sessions) * 100,
            **penalty_details
        }
        
        chromosome.fitness = fitness
        return fitness





class GeneticOperators:
    """Optimized genetic operators for speed"""
    
    @staticmethod
    def tournament_selection(population, size=3):
        """Fast tournament selection"""
        tournament = random.sample(population, min(size, len(population)))
        return max(tournament, key=lambda x: x.fitness)
    
    @staticmethod
    def fast_crossover(parent1, parent2):
        """Fast crossover mixing 30% of assignments"""
        child = parent1.copy()
        
        for session in child.sessions:
            if random.random() < 0.3:
                session_key = session.key()
                if session_key in parent2.assignments:
                    child.assignments[session_key] = parent2.assignments[session_key]
        
        return child
    
    @staticmethod
    def adaptive_mutation(chromosome, generation, max_generations):
        """Adaptive mutation targeting conflicts"""
        sessions = chromosome.sessions
        timeslots = chromosome.timeslots
        rooms = chromosome.rooms
        
        base_rate = 0.25 * (1 - generation / max_generations)
        
        lab_rooms = rooms[rooms['type'] == 'LAB']['room_id'].tolist()
        lecture_rooms = rooms[rooms['type'] == 'LECTURE']['room_id'].tolist()
        
        days = timeslots["day"].unique()
        slots_by_day = {}
        for day in days:
            day_slots = timeslots[timeslots["day"] == day]
            slots_by_day[day] = day_slots["id"].tolist()
        
        FitnessCalculator.calculate(chromosome)
        penalty_info = chromosome.penalty_info
        
        conflict_sessions = []
        for session in sessions:
            session_key = session.key()
            if session_key in chromosome.assignments:
                start_slot, _ = chromosome.assignments[session_key]
                
                conflict_factor = 1.0
                if penalty_info['teacher_conflicts'] > 0:
                    conflict_factor *= 2.0
                
                if random.random() < base_rate * conflict_factor:
                    conflict_sessions.append(session)
        
        for session in conflict_sessions:
            session_key = session.key()
            room_pool = lab_rooms if session.is_lab else lecture_rooms
            
            day = random.choice(days)
            day_slots = slots_by_day[day]
            
            if len(day_slots) >= session.slots_needed:
                start_idx = random.randint(0, len(day_slots) - session.slots_needed)
                start_slot = day_slots[start_idx]
                room_id = random.choice(room_pool)
                
                chromosome.assignments[session_key] = (start_slot, room_id)
        
        return chromosome
    
    @staticmethod
    def repair_fast(chromosome):
        """Fast repair of obvious violations"""
        sessions = chromosome.sessions
        rooms = chromosome.rooms
        
        room_type_map = {row['room_id']: row['type'] for _, row in rooms.iterrows()}
        lab_rooms = rooms[rooms['type'] == 'LAB']['room_id'].tolist()
        lecture_rooms = rooms[rooms['type'] == 'LECTURE']['room_id'].tolist()
        
        for session in sessions:
            session_key = session.key()
            if session_key in chromosome.assignments:
                start_slot, room_id = chromosome.assignments[session_key]
                
                if room_id in room_type_map:
                    room_type = room_type_map[room_id]
                    if session.is_lab and room_type != 'LAB':
                        if lab_rooms:
                            new_room = random.choice(lab_rooms)
                            chromosome.assignments[session_key] = (start_slot, new_room)
                    elif not session.is_lab and room_type != 'LECTURE':
                        if lecture_rooms:
                            new_room = random.choice(lecture_rooms)
                            chromosome.assignments[session_key] = (start_slot, new_room)
        
        return chromosome





class FastGeneticAlgorithm:
    """Genetic Algorithm optimized for LARGE problems"""
    
    def __init__(self, sessions, timeslots, rooms):
        self.sessions = sessions
        self.timeslots = timeslots
        self.rooms = rooms
        
        problem_size = len(sessions)
        
        if problem_size > 200:
            self.population_size = min(100, max(80, problem_size // 5))
            self.generations = min(150, max(100, problem_size // 3))
            self.elite_size = max(5, self.population_size // 20)
        else:
            self.population_size = min(80, max(50, problem_size * 2))
            self.generations = min(100, max(60, problem_size * 3))
            self.elite_size = max(3, self.population_size // 15)
        
        print(f"\nGA PARAMETERS for {problem_size} sessions:")
        print(f"  Population: {self.population_size}")
        print(f"  Generations: {self.generations}")
        print(f"  Elite: {self.elite_size}")
        print(f"  Target Fitness: >0.8")
    
    def initialize_population_fast(self):  
        """Fast population initialization"""
        population = []
        
        for i in range(self.population_size):
            chrom = Chromosome(self.sessions, self.timeslots, self.rooms)
            FitnessCalculator.calculate(chrom)
            population.append(chrom)
        
        return population
    
    def evolve(self):
        """MAIN EVOLUTION LOOP - Updated for large problems"""
        start_time = time.time()
        population = self.initialize_population_fast()
        
        best_chromosome = population[0]
        best_fitness = best_chromosome.fitness
        fitness_history = []
        penalty_history = []
        
        print(f"\n{'='*60}")
        print(f"STARTING EVOLUTION ({len(self.sessions)} sessions)")
        print(f"{'='*60}")
        
        generation = 0
        stagnation = 0
        
        for generation in range(self.generations):
            for chrom in population:
                FitnessCalculator.calculate(chrom)
            
            population.sort(key=lambda x: x.fitness, reverse=True)
            current_best = population[0]
            
            if current_best.fitness > best_fitness:
                best_fitness = current_best.fitness
                best_chromosome = current_best.copy()
                stagnation = 0
                print(f"   Gen {generation:3d}: New best! Fitness = {best_fitness:.4f}, "
                      f"Penalty = {current_best.penalty_info['total_penalty']}")
            else:
                stagnation += 1
            
            fitness_history.append(best_fitness)
            penalty_history.append(current_best.penalty_info['total_penalty'])
            
            if best_fitness >= 0.8:  
                print(f"\n GOOD FITNESS ACHIEVED at generation {generation}: "
                      f"Fitness = {best_fitness:.4f}")
                break
            
            if stagnation > 10:
                print(f"  Stagnation detected at generation {generation}, injecting diversity...")
                
                population = population[:self.population_size // 2]
                for _ in range(self.population_size // 2):
                    new_chrom = Chromosome(self.sessions, self.timeslots, self.rooms)
                    FitnessCalculator.calculate(new_chrom)
                    population.append(new_chrom)
                
                population.sort(key=lambda x: x.fitness, reverse=True)
                stagnation = 0
            
            if generation % 10 == 0:
                penalty = current_best.penalty_info['total_penalty']
                assigned = current_best.penalty_info['assigned_sessions']
                print(f"   Gen {generation:3d}: Fit={current_best.fitness:.4f}, "
                      f"Pen={penalty}, Assigned={assigned}/{len(self.sessions)}")
            
            next_gen = []
            
            next_gen.extend(population[:self.elite_size])
            
            while len(next_gen) < self.population_size:
                parent1 = GeneticOperators.tournament_selection(population)
                parent2 = GeneticOperators.tournament_selection(population)
                
                child = GeneticOperators.fast_crossover(parent1, parent2)
                child = GeneticOperators.adaptive_mutation(child, generation, self.generations)
                child = GeneticOperators.repair_fast(child)
                
                next_gen.append(child)
            
            population = next_gen
        
        FitnessCalculator.calculate(best_chromosome)
        elapsed = time.time() - start_time
        
        print(f"\n Evolution completed in {elapsed:.1f} seconds")
        print(f"Final Fitness: {best_chromosome.fitness:.6f}")
        print(f"Generations run: {generation+1}")
        print(f"Best Fitness History: {min(fitness_history):.4f} → {max(fitness_history):.4f}")
        
        avg_fitness_history = [sum(fitness_history[:i+1])/(i+1) for i in range(len(fitness_history))]
        
        return best_chromosome, fitness_history, penalty_history, avg_fitness_history




class FitnessGraphGenerator:
    """Generate fitness convergence graphs"""
    
    @staticmethod
    def generate_convergence_graph(fitness_history, penalty_history, avg_fitness_history):
        """Generate and save convergence graph - Thread-safe version"""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        
        fig = Figure(figsize=(10, 5))
        canvas = FigureCanvasAgg(fig)
        
        ax1 = fig.add_subplot(111)
        
        generations = range(len(fitness_history))
        ax1.plot(generations, fitness_history, 'b-', linewidth=2.5, label='Best Fitness', alpha=0.8)
        ax1.plot(generations, avg_fitness_history, 'g--', linewidth=2, label='Average Fitness', alpha=0.7)
        ax1.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax1.set_ylabel('Fitness Score', fontsize=12, fontweight='bold')
        ax1.set_title('Fitness Convergence', fontsize=14, fontweight='bold', pad=15)
        ax1.grid(True, alpha=0.3, linestyle='--')
        ax1.legend(loc='lower right', fontsize=10)
        ax1.set_facecolor('#f8f9fa')
        ax1.axhline(y=0.9, color='r', linestyle='--', alpha=0.5, label='Target (0.9)')
        
        final_fitness = fitness_history[-1] if fitness_history else 0
        final_penalty = penalty_history[-1] if penalty_history else 0
        
        ax1.text(0.02, 0.98, f'Final Fitness: {final_fitness:.4f}', 
                transform=ax1.transAxes, fontsize=10, verticalalignment='top',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        
        ax1.text(0.02, 0.90, f'Final Penalty: {final_penalty}', 
                transform=ax1.transAxes, fontsize=10, verticalalignment='top',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        
        fig.tight_layout()
        
        fig.savefig('static/fitness_graph.png', dpi=100, bbox_inches='tight')
        
        img_bytes = io.BytesIO()
        fig.savefig(img_bytes, format='png', dpi=100, bbox_inches='tight')
        img_bytes.seek(0)
        img_base64 = base64.b64encode(img_bytes.getvalue()).decode('utf-8')
        
        return img_base64
    
    @staticmethod
    def generate_html_graph_embed(img_base64):
        """Generate HTML for embedding the graph"""
        return f'''
        <div class="graph-container">
            <h3><i class="fas fa-chart-line"></i> Genetic Algorithm Convergence</h3>
            <div class="graph-description">
                <p>The genetic algorithm evolution progress:</p>
                <ul>
                    <li><strong>Blue line:</strong> Best fitness found</li>
                    <li><strong>Green dashed:</strong> Average population fitness</li>
                    <li><strong>Red dashed:</strong> Target fitness line (0.9)</li>
                </ul>
            </div>
            <div class="graph-image">
                <img src="data:image/png;base64,{img_base64}" 
                     alt="Fitness Convergence Graph" 
                     style="max-width: 100%; border-radius: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
            </div>
        </div>
        '''




class FastTimetableVisualizer:
    """Fast HTML timetable generation with TRANSPOSED layout (Rooms as rows, Time as columns)"""
    
    @staticmethod
    def generate_html(chromosome, filename="timetable.html"):
        sessions = chromosome.sessions
        timeslots = chromosome.timeslots
        rooms = chromosome.rooms
        
        timeslot_map = {row['id']: row for _, row in timeslots.iterrows()}
        session_map = {s.key(): s for s in sessions}
        
        assignment_map = {}
        for s_key, (start_slot, room_id) in chromosome.assignments.items():
            if start_slot in timeslot_map:
                day = timeslot_map[start_slot]['day']
                assignment_map[(day, start_slot, room_id)] = session_map.get(s_key)
        
        days = sorted(timeslots['day'].unique())
        
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>AI Timetable Schedule - Transposed View</title>
            <style>
                body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 20px; background: #f5f5f5; }
                .container { max-width: 99%; margin: auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                h1, h2 { color: #2c3e50; text-align: center; }
                .stats { background: #e8f4f8; padding: 15px; border-radius: 5px; margin-bottom: 20px; display: flex; justify-content: space-around; flex-wrap: wrap; }
                .stat-item { margin: 10px; padding: 10px 20px; background: white; border-radius: 5px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
                .stat-good { color: #27ae60; font-weight: bold; }
                .stat-bad { color: #e74c3c; font-weight: bold; }
                .day-section { margin-bottom: 40px; overflow-x: auto; }
                .day-title { background: linear-gradient(135deg, #2c3e50, #4a6491); color: white; padding: 15px; border-radius: 8px; margin: 20px 0 10px 0; font-size: 1.4em; text-align: center; }
                table { border-collapse: collapse; width: 100%; margin: 10px 0; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                th, td { border: 1px solid #ddd; padding: 8px; text-align: center; font-size: 12px; }
                th { background: #2c3e50; color: white; position: sticky; }
                .session-cell { border-radius: 4px; padding: 6px; margin: 2px; font-size: 11px; line-height: 1.3; }
                .lab-session { background: #ffebee; border-left: 4px solid #e74c3c; }
                .lecture-session { background: #e8f5e8; border-left: 4px solid #27ae60; }
                .multi-slot { vertical-align: middle; }
                .room-header { background: #34495e !important; color: white; font-weight: bold; }
                .time-header { background: #2c3e50 !important; white-space: nowrap; }
                .room-type { font-size: 10px; color: #95a5a6; font-style: italic; }
                .empty-room { background: #f9f9f9; color: #bdc3c7; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>📅 AI Timetable Schedule - Room View</h1>
                <h2>Generated using Fast Genetic Algorithm (Rooms vs Time)</h2>
        """
        
        penalty_info = chromosome.penalty_info
        html += f"""
                <div class="stats">
                    <div class="stat-item">
                        <div style="font-size: 14px; color: #7f8c8d;">Fitness Score</div>
                        <div class="{'stat-good' if chromosome.fitness > 0.8 else 'stat-bad'}" style="font-size: 18px;">{chromosome.fitness:.4f}</div>
                    </div>
                    <div class="stat-item">
                        <div style="font-size: 14px; color: #7f8c8d;">Total Penalty</div>
                        <div class="{'stat-good' if penalty_info['total_penalty'] == 0 else 'stat-bad'}" style="font-size: 18px;">{penalty_info['total_penalty']}</div>
                    </div>
                    <div class="stat-item">
                        <div style="font-size: 14px; color: #7f8c8d;">Assigned Sessions</div>
                        <div style="font-size: 18px; color: #3498db;">{penalty_info['assigned_sessions']}/{len(sessions)}</div>
                    </div>
                </div>
        """
        
        for day in days:
            html += f'<div class="day-section">'
            html += f'<h3 class="day-title">{day}</h3>'
            html += '<table>'
            
            day_slots = timeslots[timeslots['day'] == day].sort_values('start_time')
            day_slots_list = day_slots["id"].tolist()
            day_slots_times = day_slots["start_time"].tolist()
            
            html += '<tr>'
            html += '<th class="room-header">Room / Time</th>'  
            
            for idx, time_str in enumerate(day_slots_times):
                colspan = 1
                html += f'<th class="time-header">{time_str}</th>'
            
            html += '</tr>'
            
            room_count = len(rooms)
            slot_count = len(day_slots_list)
            
            occupied_grid = [[None for _ in range(slot_count)] for _ in range(room_count)]
            
            for room_idx, room in rooms.iterrows():
                room_id = room['room_id']
                
                for slot_idx, slot_id in enumerate(day_slots_list):
                    session = assignment_map.get((day, slot_id, room_id))
                    if session:
                        occupied_grid[room_idx][slot_idx] = session
            
            for room_idx, room in rooms.iterrows():
                room_id = room['room_id']
                room_type = room['type']
                
                html += f'<tr>'
                html += f'<td class="room-header">{room_id}<br><span class="room-type">{room_type}</span></td>'
                
                slot_idx = 0
                while slot_idx < slot_count:
                    session = occupied_grid[room_idx][slot_idx]
                    
                    if session:
                        session_slots_needed = session.slots_needed
                        
                        session_class = "lab-session" if session.is_lab else "lecture-session"
                        
                        html += f'''
                        <td colspan="{session_slots_needed}" class="multi-slot">
                            <div class="session-cell {session_class}">
                                <strong>{session.course_name}</strong><br>
                                {session.teacher_name}<br>
                                Sec: {session.section_id}<br>
                                <small>{session.duration} min</small>
                            </div>
                        </td>
                        '''
                        
                        slot_idx += session_slots_needed
                    else:
                        html += '<td class="empty-room">—</td>'
                        slot_idx += 1
                
                html += '</tr>'
            
            html += '</table></div>'
        
        html += f"""
                <div style="margin-top: 40px; padding: 20px; background: #f8f9fa; border-radius: 10px;">
                    <h3 style="color: #2c3e50;">Schedule Summary - Room View</h3>
                    <p><strong>Layout:</strong> Rooms are listed vertically (rows), time slots horizontally (columns)</p>
                    <p><strong>Room Legend:</strong> <span style="color: #e74c3c; font-weight: bold;">■</span> Lab Sessions | <span style="color: #27ae60; font-weight: bold;">■</span> Lecture Sessions</p>
                    <p><strong>Quality:</strong> { 'Excellent' if chromosome.fitness > 0.9 else 'Good' if chromosome.fitness > 0.8 else 'Needs Improvement' }</p>
                    <p><strong>Room Utilization:</strong> {penalty_info['assigned_sessions']} sessions scheduled across {len(rooms)} rooms</p>
                    <p><strong>Generated:</strong> {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"✓ Transposed timetable saved as '{filename}'")
        return html





def run_scheduler(timetable_csv, rooms_csv):
    """Main scheduler function for Flask - returns all needed data"""
    print("\n" + "="*80)
    print(" FAST TIMETABLE SCHEDULER")
    print("Target: Fitness > 0.9 in minimal time")
    print("="*80)
    
    start_time = time.time()
    
    try:
        sessions = load_sessions_from_csv(timetable_csv)
        rooms = load_rooms_from_csv(rooms_csv)
        timeslots = build_timeslots_enhanced()
        
    except Exception as e:
        print(f"\n Error loading files: {e}")
        return {
            "status": "error",
            "error": str(e)
        }
    
    print("\n RUNNING FAST GENETIC ALGORITHM...")
    
    ga = FastGeneticAlgorithm(sessions, timeslots, rooms)
    best_schedule, fitness_history, penalty_history, avg_fitness_history = ga.evolve()
    
    graph_generator = FitnessGraphGenerator()
    graph_base64 = graph_generator.generate_convergence_graph(
        fitness_history, penalty_history, avg_fitness_history
    )
    
    graph_path = "static/fitness_graph.png"
    graph_bytes = base64.b64decode(graph_base64)
    with open(graph_path, "wb") as f:
        f.write(graph_bytes)
    
    html_file = "static/optimized_timetable.html"
    FastTimetableVisualizer.generate_html(best_schedule, html_file)
    
    schedule_data = []
    for s in sessions:
        s_key = s.key()
        if s_key in best_schedule.assignments:
            start_slot, room_id = best_schedule.assignments[s_key]
            
            if start_slot in timeslots['id'].values:
                ts_info = timeslots[timeslots['id'] == start_slot].iloc[0]
                
                start_dt = pd.to_datetime(ts_info['start_time'])
                end_dt = start_dt + pd.Timedelta(minutes=s.duration)
                end_time = end_dt.strftime("%H:%M")
                
                room_type = rooms[rooms['room_id'] == room_id]['type'].iloc[0]
                
                schedule_data.append({
                    'session_id': s.session_id,
                    'course_name': s.course_name,
                    'teacher_name': s.teacher_name,
                    'section_id': s.section_id,
                    'duration': s.duration,
                    'is_lab': s.is_lab,
                    'day': ts_info['day'],
                    'start_time': ts_info['start_time'],
                    'end_time': end_time,
                    'room_id': room_id,
                    'room_type': room_type
                })
    
    csv_path = "static/generated_schedule.csv"
    pd.DataFrame(schedule_data).to_csv(csv_path, index=False)
    
    copy_files_to_output()
    
    elapsed = time.time() - start_time
    
    penalty_info = best_schedule.penalty_info
    
    print("\n" + "="*80)
    print("🎯 FINAL RESULTS")
    print("="*80)
    print(f"⏱️  Total Time: {elapsed:.1f} seconds")
    print(f"🏆 Fitness Score: {penalty_info['fitness']:.6f}")
    
    return {
        "status": "success",
        "fitness": best_schedule.fitness,
        "penalty": best_schedule.penalty_info,  
        "html_file": "optimized_timetable.html",
        "csv_file": "generated_schedule.csv",
        "graph_file": "fitness_graph.png",
        "graph_base64": graph_base64,
        "generations": len(fitness_history),
        "final_penalty": penalty_history[-1],
        "fitness_history": fitness_history,
        "penalty_history": penalty_history,
        "execution_time": elapsed
    }




def copy_files_to_output():
    """Copy generated files from static to output folder for Flask"""
    import shutil
    import os
    
    files_to_copy = [
        ("static/optimized_timetable.html", "output/optimized_timetable.html"),
        ("static/generated_schedule.csv", "output/generated_schedule.csv"),
        ("static/fitness_graph.png", "output/fitness_graph.png")
    ]
    
    for src, dst in files_to_copy:
        if os.path.exists(src):
            shutil.copy2(src, dst)
            print(f"✓ Copied {src} to {dst}")
        else:
            print(f"⚠️  File not found: {src}")


def quick_test():
    """Quick test with sample data"""
    print("Running quick test...")
    
    sample_rooms = pd.DataFrame({
        'room_id': ['LAB-101', 'LAB-102', 'LEC-201', 'LEC-202'],
        'type': ['LAB', 'LAB', 'LECTURE', 'LECTURE'],
    })
    
    sample_sessions = [
        Session(1, "Programming", "Dr. Smith", "CS-1A", 90, False),
        Session(2, "Database Lab", "Dr. Ali", "CS-1B", 120, True),
        Session(3, "Math", "Dr. Khan", "CS-1A", 90, False),
        Session(4, "AI Lab", "Dr. Smith", "CS-1A", 180, True),
    ]
    
    timeslots = build_timeslots_enhanced()
    
    ga = FastGeneticAlgorithm(sample_sessions, timeslots, sample_rooms)
    best, _, _, _ = ga.evolve()
    
    print(f"\nTest completed! Fitness: {best.fitness:.4f}")




def run_scheduler_simple(timetable_csv, rooms_csv):
    """Simplified version that matches the Flask app's expected return format"""
    try:
        sessions = load_sessions_from_csv(timetable_csv)
        rooms = load_rooms_from_csv(rooms_csv)
        rooms['type'] = rooms['type'].astype(str).str.upper()
        rooms['room_id'] = rooms['room_id'].astype(str).str.strip()
        timeslots = build_timeslots_enhanced()
        
        ga = FastGeneticAlgorithm(sessions, timeslots, rooms)
        best_schedule, fitness_history, penalty_history, avg_fitness_history = ga.evolve()
        
        html_file = "static/optimized_timetable.html"
        FastTimetableVisualizer.generate_html(best_schedule, html_file)
        
        csv_file = "static/generated_schedule.csv"
        schedule_data = []
        for s in sessions:
            s_key = s.key()
            if s_key in best_schedule.assignments:
                start_slot, room_id = best_schedule.assignments[s_key]
                if start_slot in timeslots['id'].values:
                    ts_info = timeslots[timeslots['id'] == start_slot].iloc[0]
                    
                    start_dt = pd.to_datetime(ts_info['start_time'])
                    end_dt = start_dt + pd.Timedelta(minutes=s.duration)
                    end_time = end_dt.strftime("%H:%M")
                    
                    room_type = rooms[rooms['room_id'] == room_id]['type'].iloc[0]
                    
                    schedule_data.append({
                        'session_id': s.session_id,
                        'course_name': s.course_name,
                        'teacher_name': s.teacher_name,
                        'section_id': s.section_id,
                        'duration': s.duration,
                        'is_lab': s.is_lab,
                        'day': ts_info['day'],
                        'start_time': ts_info['start_time'],
                        'end_time': end_time,
                        'room_id': room_id,
                        'room_type': room_type
                    })
        
        pd.DataFrame(schedule_data).to_csv(csv_file, index=False)
        
        graph_file = "static/fitness_graph.png"
        graph_generator = FitnessGraphGenerator()
        graph_base64 = graph_generator.generate_convergence_graph(
            fitness_history, penalty_history, avg_fitness_history
        )
        
        graph_bytes = base64.b64decode(graph_base64)
        with open(graph_file, "wb") as f:
            f.write(graph_bytes)
        
        copy_files_to_output()
        
        return {
            "status": "success",
            "fitness": best_schedule.fitness,
            "penalty": best_schedule.penalty_info,  
            "html_file": "optimized_timetable.html",
            "csv_file": "generated_schedule.csv",
            "graph_file": "fitness_graph.png",
            "graph_base64": graph_base64,
            "generations": len(fitness_history),
            "final_penalty": penalty_history[-1],
            "fitness_history": fitness_history,
            "penalty_history": penalty_history
        }
        
    except Exception as e:
        print(f"Error: {e}")
        return {"status": "error", "error": str(e)}