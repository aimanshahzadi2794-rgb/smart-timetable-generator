from flask import Flask, render_template, request, jsonify, send_from_directory, send_file
import os
from ga_engine import run_scheduler

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "output"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/generate", methods=["POST"])
def generate():
    if 'sessions' not in request.files or 'rooms' not in request.files:
        return jsonify({"status": "error", "error": "No files uploaded"}), 400
    
    sessions = request.files["sessions"]
    rooms = request.files["rooms"]
    
    if sessions.filename == '' or rooms.filename == '':
        return jsonify({"status": "error", "error": "No file selected"}), 400
    
    sessions_path = os.path.join(UPLOAD_FOLDER, sessions.filename)
    rooms_path = os.path.join(UPLOAD_FOLDER, rooms.filename)
    
    sessions.save(sessions_path)
    rooms.save(rooms_path)
    
    result = run_scheduler(sessions_path, rooms_path)
    
    if result.get("status") == "error":
        return jsonify(result), 400
    
    return jsonify({
        "status": "success",
        "fitness": result["fitness"],
        "penalty": result["penalty"],
        "html_url": "/output/" + result["html_file"],
        "csv_url": "/output/" + result["csv_file"],
        "graph_url": "/output/" + result["graph_file"],
        "generations": result["generations"],
        "final_penalty": result["final_penalty"],
        "execution_time": result["execution_time"]
    })

@app.route("/output/<path:filename>")
def download_output(filename):
    return send_from_directory(OUTPUT_FOLDER, filename)

@app.route("/view_timetable")
def view_timetable():
    return send_file("output/optimized_timetable.html")

@app.route("/download_csv")
def download_csv():
    return send_file("output/generated_schedule.csv", 
                     as_attachment=True, 
                     download_name="timetable_schedule.csv")

@app.route("/view_graph")
def view_graph():
    return send_file("output/fitness_graph.png")

if __name__ == "__main__":
    app.run(debug=True, port=5000)