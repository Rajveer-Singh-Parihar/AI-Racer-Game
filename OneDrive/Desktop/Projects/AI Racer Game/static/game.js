const socket = io();
const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');

const speedEl = document.getElementById('speed');
const rewardEl = document.getElementById('reward');
const statusEl = document.getElementById('status');

// Track Constants (Must match server)
const TRACK_WIDTH = 800;
const TRACK_HEIGHT = 600;
const CENTER_X = TRACK_WIDTH / 2;
const CENTER_Y = TRACK_HEIGHT / 2;
const RADIUS_X = 300;
const RADIUS_Y = 200;
const TRACK_THICKNESS = 60;

let carState = {
    x: CENTER_X,
    y: CENTER_Y - RADIUS_Y,
    angle: 0,
    speed: 0,
    alive: true
};

socket.on('connect', () => {
    console.log('Connected to server');
});

socket.on('game_state', (state) => {
    carState = state;
    updateStats();
    draw();
});

function resetGame() {
    socket.emit('reset');
}

function updateStats() {
    speedEl.textContent = carState.speed.toFixed(2);
    if (carState.reward !== undefined) {
        rewardEl.textContent = carState.reward.toFixed(2);
    }
    statusEl.textContent = carState.alive ? "Alive" : "Crashed";
    statusEl.style.color = carState.alive ? "#0f0" : "#f00";
}

function draw() {
    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw Track
    ctx.beginPath();
    ctx.ellipse(CENTER_X, CENTER_Y, RADIUS_X, RADIUS_Y, 0, 0, 2 * Math.PI);
    ctx.lineWidth = TRACK_THICKNESS;
    ctx.strokeStyle = '#555';
    ctx.stroke();
    
    // Draw Track Borders (for visual clarity)
    ctx.beginPath();
    ctx.ellipse(CENTER_X, CENTER_Y, RADIUS_X - TRACK_THICKNESS/2, RADIUS_Y - TRACK_THICKNESS/2, 0, 0, 2 * Math.PI);
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#fff';
    ctx.stroke();

    ctx.beginPath();
    ctx.ellipse(CENTER_X, CENTER_Y, RADIUS_X + TRACK_THICKNESS/2, RADIUS_Y + TRACK_THICKNESS/2, 0, 0, 2 * Math.PI);
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#fff';
    ctx.stroke();

    // Draw Car
    ctx.save();
    ctx.translate(carState.x, carState.y);
    ctx.rotate(carState.angle * Math.PI / 180);
    
    // Car Body
    ctx.fillStyle = carState.alive ? 'red' : 'gray';
    ctx.fillRect(-10, -5, 20, 10); // Simple rectangle car
    
    // Headlights (to see direction)
    ctx.fillStyle = 'yellow';
    ctx.fillRect(8, -4, 2, 2);
    ctx.fillRect(8, 2, 2, 2);

    ctx.restore();
}
