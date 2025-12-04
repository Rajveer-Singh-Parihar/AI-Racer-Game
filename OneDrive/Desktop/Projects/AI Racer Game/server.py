from flask import Flask, render_template
from flask_socketio import SocketIO, emit
import math
import time
import json
from threading import Lock

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Game Constants
TRACK_WIDTH = 800
TRACK_HEIGHT = 600
CAR_SIZE = 20
MAX_SPEED = 10
ACCELERATION = 0.2
FRICTION = 0.05
TURN_SPEED = 5

# Simple Oval Track (Waypoints)
CENTER_X = TRACK_WIDTH // 2
CENTER_Y = TRACK_HEIGHT // 2
RADIUS_X = 300
RADIUS_Y = 200
TRACK_THICKNESS = 60

class GameState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.car_x = CENTER_X
        self.car_y = CENTER_Y - RADIUS_Y # Start at top
        self.car_angle = 0 # Pointing right
        self.car_speed = 0
        self.alive = True
        self.lap_start_time = time.time()
        self.last_update = time.time()
        self.total_reward = 0
        self.steps = 0

    def update(self, action):
        if not self.alive:
            return

        # Action: 0=Nothing, 1=Left, 2=Right, 3=Accel, 4=Brake
        # Or dictionary: {'turnleft': bool, 'turnright': bool, 'accel': bool, 'brake': bool}
        
        # Physics
        if action.get('accel'):
            self.car_speed += ACCELERATION
        if action.get('brake'):
            self.car_speed -= ACCELERATION
        
        # Friction
        if self.car_speed > 0:
            self.car_speed -= FRICTION
        elif self.car_speed < 0:
            self.car_speed += FRICTION
            
        # Cap speed
        self.car_speed = max(0, min(self.car_speed, MAX_SPEED))

        # Turning
        if self.car_speed > 0.1: # Only turn if moving
            if action.get('turnleft'):
                self.car_angle -= TURN_SPEED
            if action.get('turnright'):
                self.car_angle += TURN_SPEED

        # Move
        rad = math.radians(self.car_angle)
        self.car_x += math.cos(rad) * self.car_speed
        self.car_y += math.sin(rad) * self.car_speed

        # Collision Detection (Simple distance from center for oval)
        # Oval equation: (x-h)^2/a^2 + (y-k)^2/b^2 <= 1
        # We want the car to be within the track ring.
        
        dx = self.car_x - CENTER_X
        dy = self.car_y - CENTER_Y
        
        # Distance from center normalized to radius (approximate for oval)
        # A better way for oval track collision:
        # Check distance to the ellipse curve.
        # For simplicity, let's just check if we are roughly on the track.
        # Let's use a perfect circle for v1 to be robust, or just the ellipse math.
        
        # Ellipse radius at this angle
        angle_to_center = math.atan2(dy, dx)
        ellipse_radius = (RADIUS_X * RADIUS_Y) / math.sqrt((RADIUS_Y * math.cos(angle_to_center))**2 + (RADIUS_X * math.sin(angle_to_center))**2)
        
        dist_from_center = math.sqrt(dx**2 + dy**2)
        
        if dist_from_center < ellipse_radius - TRACK_THICKNESS/2 or dist_from_center > ellipse_radius + TRACK_THICKNESS/2:
            self.alive = False
            # Crash penalty
            return -100, True # Reward, Done

        # Reward: Speed + Progress
        # Progress can be measured by angle change around the center
        reward = self.car_speed * 0.1
        if not self.alive:
            reward = -100
            
        return reward, False

    def get_state(self):
        return {
            'x': self.car_x,
            'y': self.car_y,
            'angle': self.car_angle,
            'speed': self.car_speed,
            'alive': self.alive
        }

game = GameState()

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def connect():
    print('Client connected')
    emit('game_state', game.get_state())

@socketio.on('action')
def handle_action(data):
    # data is expected to be {'turnleft': bool, ...}
    reward, done = game.update(data)
    
    state = game.get_state()
    state['reward'] = reward
    state['done'] = done
    
    emit('game_state', state)
    
    if done:
        game.reset()
        emit('game_state', game.get_state()) # Send reset state

@socketio.on('reset')
def handle_reset():
    game.reset()
    emit('game_state', game.get_state())

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)
