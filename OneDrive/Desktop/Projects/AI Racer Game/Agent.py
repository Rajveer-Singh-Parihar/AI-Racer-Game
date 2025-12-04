import socketio
import random
import pickle
import os
import math
import numpy as np

# Constants
ACTIONS = [
    {}, # 0: Do nothing
    {'turnleft': True}, # 1: Left
    {'turnright': True}, # 2: Right
    {'accel': True}, # 3: Accel
    {'brake': True}, # 4: Brake
]

ALPHA = 0.1  # Learning Rate
GAMMA = 0.9  # Discount Factor
EPSILON = 0.1 # Exploration Rate

TRACK_WIDTH = 800
TRACK_HEIGHT = 600
CENTER_X = TRACK_WIDTH // 2
CENTER_Y = TRACK_HEIGHT // 2
RADIUS_X = 300
RADIUS_Y = 200

class Agent:
    def __init__(self, username="bot"):
        self.sio = socketio.Client()
        self.username = username
        self.q_table_path = f"{self.username}_q_table.pkl"
        self.q_table = self.load_q_table()
        
        self.last_state = None
        self.last_action_idx = None
        self.connected = False
        self.first_state_received = False
        
        self.sio.on('connect', self.on_connect)
        self.sio.on('disconnect', self.on_disconnect)
        self.sio.on('game_state', self.on_game_state)

    def load_q_table(self):
        if os.path.exists(self.q_table_path):
            with open(self.q_table_path, 'rb') as f:
                return pickle.load(f)
        return {}

    def save_q_table(self):
        with open(self.q_table_path, 'wb') as f:
            pickle.dump(self.q_table, f)

    def on_connect(self):
        print("✓ Connected to server")
        self.connected = True
        # Send initial action to start the game loop
        try:
            # Send a no-op action to get the game started
            self.sio.emit('action', {})
        except Exception as e:
            print(f"Warning: Could not send initial action: {e}")

    def on_disconnect(self):
        print("✗ Disconnected from server")
        self.connected = False
        self.save_q_table()


    def get_discrete_state(self, state):
        # Calculate distance from center and angle relative to tangent
        dx = state['x'] - CENTER_X
        dy = state['y'] - CENTER_Y
        
        # Current angle from center
        angle_from_center = math.atan2(dy, dx)
        
        # Ideal angle (tangent to the oval)
        # For a circle, tangent is angle + 90 degrees.
        # For an ellipse, it's a bit more complex, but let's approximate with circle logic for now
        # or calculate the tangent of the ellipse at that point.
        # Tangent vector (-y/b^2, x/a^2)
        tx = -dy / (RADIUS_Y**2)
        ty = dx / (RADIUS_X**2)
        ideal_angle = math.degrees(math.atan2(ty, tx))
        
        # Car angle relative to ideal angle
        car_angle = state['angle'] % 360
        angle_diff = (car_angle - ideal_angle + 180) % 360 - 180
        
        # Discretize Angle Diff
        if angle_diff < -20: angle_bin = 0
        elif angle_diff < -10: angle_bin = 1
        elif angle_diff < 0: angle_bin = 2
        elif angle_diff < 10: angle_bin = 3
        elif angle_diff < 20: angle_bin = 4
        else: angle_bin = 5
        
        # Discretize Distance from "track center line"
        # Ellipse radius at this angle
        ellipse_radius = (RADIUS_X * RADIUS_Y) / math.sqrt((RADIUS_Y * math.cos(angle_from_center))**2 + (RADIUS_X * math.sin(angle_from_center))**2)
        dist_from_center = math.sqrt(dx**2 + dy**2)
        dist_error = dist_from_center - ellipse_radius
        
        if dist_error < -20: dist_bin = 0
        elif dist_error < -10: dist_bin = 1
        elif dist_error < 0: dist_bin = 2
        elif dist_error < 10: dist_bin = 3
        elif dist_error < 20: dist_bin = 4
        else: dist_bin = 5
        
        # Speed bin
        speed = state['speed']
        if speed < 2: speed_bin = 0
        elif speed < 5: speed_bin = 1
        else: speed_bin = 2
        
        return (dist_bin, angle_bin, speed_bin)

    def choose_action(self, state_key):
        if random.random() < EPSILON:
            return random.randint(0, len(ACTIONS) - 1)
        
        if state_key not in self.q_table:
            self.q_table[state_key] = [0] * len(ACTIONS)
            
        return np.argmax(self.q_table[state_key])

    def on_game_state(self, state):
        # Check connection status - use sio.connected as it's more reliable
        # On first state, we might receive it before on_connect completes, so be lenient
        if not self.first_state_received:
            # First state - mark as received and ensure we're marked as connected
            self.first_state_received = True
            if hasattr(self.sio, 'connected') and self.sio.connected:
                self.connected = True
        elif not hasattr(self.sio, 'connected') or not self.sio.connected:
            # If we get here after first state, connection is lost
            return
        
        # Update connected flag to match actual connection status
        if hasattr(self.sio, 'connected'):
            self.connected = self.sio.connected
        
        if not state['alive']:
            # Crashed
            reward = -100
            if self.last_state is not None:
                self.update_q_table(self.last_state, self.last_action_idx, reward, None)
            
            self.last_state = None
            self.last_action_idx = None
            # Server will reset automatically or we wait for reset state
            return

        current_state_key = self.get_discrete_state(state)
        reward = state.get('reward', 0)

        # Update Q-Table for previous step
        if self.last_state is not None:
            self.update_q_table(self.last_state, self.last_action_idx, reward, current_state_key)

        # Choose next action
        action_idx = self.choose_action(current_state_key)
        action = ACTIONS[action_idx]
        
        self.last_state = current_state_key
        self.last_action_idx = action_idx
        
        # Only emit if connected
        try:
            if self.sio.connected:
                self.sio.emit('action', action)
            else:
                print("Warning: Cannot emit action - not connected")
                self.connected = False
        except Exception as e:
            print(f"Error emitting action: {e}")
            self.connected = False
            # Try to reconnect
            try:
                if not self.sio.connected:
                    print("Attempting to reconnect...")
                    self.sio.connect('http://localhost:5000', wait_timeout=5)
            except:
                pass

    def update_q_table(self, prev_state, action_idx, reward, next_state):
        if prev_state not in self.q_table:
            self.q_table[prev_state] = [0] * len(ACTIONS)
            
        current_q = self.q_table[prev_state][action_idx]
        
        if next_state is None:
            max_future_q = 0
        else:
            if next_state not in self.q_table:
                self.q_table[next_state] = [0] * len(ACTIONS)
            max_future_q = np.max(self.q_table[next_state])
            
        new_q = (1 - ALPHA) * current_q + ALPHA * (reward + GAMMA * max_future_q)
        self.q_table[prev_state][action_idx] = new_q

    def run(self):
        try:
            print(f"Connecting to server as {self.username}...")
            self.sio.connect('http://localhost:5000', wait_timeout=10)
            # Wait a moment for connection to fully establish
            import time
            time.sleep(0.1)
            
            # Verify connection
            if self.sio.connected:
                print("✓ Connection established successfully")
                print("Waiting for events...")
                self.sio.wait()
            else:
                print("✗ Connection failed - server may not be running")
                print("Make sure to start server.py first!")
        except KeyboardInterrupt:
            print("\n\nShutting down gracefully...")
            self.save_q_table()
            try:
                if self.sio.connected:
                    self.sio.disconnect()
            except:
                pass
            print("Q-table saved. Goodbye!")
        except Exception as e:
            error_type = type(e).__name__
            if 'Connection' in error_type or 'timeout' in str(e).lower():
                print(f"✗ Connection failed: {e}")
                print("\nTroubleshooting:")
                print("1. Make sure server.py is running")
                print("2. Check that port 5000 is not in use")
                print("3. Try restarting the server")
            else:
                print(f"✗ Error ({error_type}): {e}")
            
            # Save Q-table even on error
            try:
                self.save_q_table()
            except:
                pass

if __name__ == "__main__":
    agent = Agent()
    agent.run()