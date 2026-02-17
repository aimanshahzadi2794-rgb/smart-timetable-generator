let sessionsFile, roomsFile;
let timetableHTML = "";
let htmlURL = "";
let csvURL = "";
let graphURL = "";

document.getElementById('sessionsFile').addEventListener('change', function(e) {
    sessionsFile = e.target.files[0];
    document.getElementById('sessionsName').textContent = sessionsFile.name;
});

document.getElementById('roomsFile').addEventListener('change', function(e) {
    roomsFile = e.target.files[0];
    document.getElementById('roomsName').textContent = roomsFile.name;
});

async function generateTimetable() {
    if (!sessionsFile || !roomsFile) {
        alert("Please upload both sessions and rooms files!");
        return;
    }

    const statusEl = document.getElementById('status');
    const generateBtn = document.querySelector('.generate-btn');
    const resultDiv = document.getElementById('resultDiv');
    
    statusEl.textContent = "Generating timetable, please wait...";
    generateBtn.disabled = true;
    generateBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
    resultDiv.innerHTML = '';

    let formData = new FormData();
    formData.append("sessions", sessionsFile);
    formData.append("rooms", roomsFile);

    try {
        const res = await fetch("/generate", {
            method: "POST",
            body: formData
        });

        if (!res.ok) {
            throw new Error("Server error: " + res.status);
        }

        const data = await res.json();

        if (data.status === "success") {
            htmlURL = data.html_url;
            csvURL = data.csv_url;
            graphURL = data.graph_url;

            resultDiv.innerHTML = `
                <div class="results-card">
                    <h3><i class="fas fa-check-circle"></i> Timetable Generated Successfully!</h3>
                    <div class="stats-grid">
                        <div class="stat-item">
                            <div class="stat-label">Fitness Score</div>
                            <div class="stat-value ${data.fitness > 0.8 ? 'stat-good' : 'stat-bad'}">
                                ${data.fitness.toFixed(4)}
                            </div>
                            <div class="stat-desc">${data.fitness > 0.9 ? 'Excellent' : data.fitness > 0.8 ? 'Good' : 'Needs Improvement'}</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Total Penalty</div>
                            <div class="stat-value ${data.penalty.total_penalty === 0 ? 'stat-good' : 'stat-bad'}">
                                ${data.penalty.total_penalty}
                            </div>
                            <div class="stat-desc">${data.penalty.total_penalty === 0 ? 'Perfect!' : 'Conflicts found'}</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Generations</div>
                            <div class="stat-value">${data.generations}</div>
                            <div class="stat-desc">GA iterations</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Time</div>
                            <div class="stat-value">${data.execution_time ? data.execution_time.toFixed(1) + 's' : 'N/A'}</div>
                            <div class="stat-desc">Execution time</div>
                        </div>
                    </div>
                    
                    <div class="penalty-details">
                        <h4>Penalty Breakdown:</h4>
                        <div class="penalty-grid">
                            <span>Teacher Conflicts: ${data.penalty.teacher_conflicts || 0}</span>
                            <span>Section Conflicts: ${data.penalty.section_conflicts || 0}</span>
                            <span>Room Conflicts: ${data.penalty.room_conflicts || 0}</span>
                            <span>Room Type Mismatches: ${data.penalty.room_type_mismatches || 0}</span>
                            <span>Unassigned: ${data.penalty.unassigned_sessions || 0}</span>
                        </div>
                    </div>
                    
                    <div class="action-buttons">
                        <button class="action-btn" onclick="viewTimetable()">
                            <i class="fas fa-eye"></i> View Timetable
                        </button>
                        <button class="action-btn" onclick="viewGraph()">
                            <i class="fas fa-chart-line"></i> View Fitness Graph
                        </button>
                        <button class="action-btn" onclick="downloadCSV()">
                            <i class="fas fa-download"></i> Download CSV
                        </button>
                    </div>
                </div>
            `;

            document.getElementById('timetableContainer').innerHTML = `
                <div class="timetable-frame-container">
                    <div class="frame-header">
                        <h4><i class="fas fa-calendar-alt"></i> Generated Timetable Preview</h4>
                        <div class="frame-actions">
                            <button class="frame-btn" onclick="openInNewTab('${htmlURL}')">
                                <i class="fas fa-external-link-alt"></i> Open Fullscreen
                            </button>
                        </div>
                    </div>
                    <iframe 
                        src="${htmlURL}" 
                        width="100%" 
                        height="600px" 
                        class="timetable-frame"
                        id="timetableFrame">
                    </iframe>
                </div>
            `;

            statusEl.textContent = "Timetable generated successfully!";
            
            document.getElementById('resultDiv').scrollIntoView({ behavior: 'smooth' });
            
        } else {
            statusEl.textContent = `Error: ${data.error || 'Unknown error'}`;
            resultDiv.innerHTML = `<div class="error-card"> ${data.error || 'Failed to generate timetable'}</div>`;
        }
    } catch (err) {
        statusEl.textContent = `Error: ${err.message}`;
        resultDiv.innerHTML = `<div class="error-card"> ${err.message}</div>`;
    } finally {
        generateBtn.disabled = false;
        generateBtn.innerHTML = '<i class="fas fa-robot"></i> Generate Timetable';
    }
}

function viewTimetable() {
    if (!htmlURL) {
        alert("Please generate timetable first!");
        return;
    }
    openInNewTab(htmlURL);
}

function viewGraph() {
    if (!graphURL) {
        alert("Please generate timetable first!");
        return;
    }
    openInNewTab(graphURL);
}

function downloadCSV() {
    if (!csvURL) {
        alert("Please generate timetable first!");
        return;
    }
    
    const a = document.createElement("a");
    a.href = csvURL;
    a.download = "timetable_schedule.csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

function openInNewTab(url) {
    window.open(url, '_blank');
}

document.querySelector(".generate-btn").addEventListener("click", generateTimetable);

async function download(type) {
    if (type === "html") {
        if (!htmlURL) {
            alert("Please generate timetable first!");
            return;
        }
        
        try {
            const response = await fetch(htmlURL);
            const htmlContent = await response.text();
            
            const blob = new Blob([htmlContent], { type: 'text/html' });
            const url = window.URL.createObjectURL(blob);
            
            const a = document.createElement("a");
            a.href = url;
            a.download = "timetable.html";
            document.body.appendChild(a);
            a.click();
            
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        } catch (err) {
            alert("Error downloading HTML: " + err.message);
        }
    }
    else if (type === "xlsx") {
        if (!csvURL) {
            alert("Please generate timetable first!");
            return;
        }
        
        downloadCSV(); 
    }
}