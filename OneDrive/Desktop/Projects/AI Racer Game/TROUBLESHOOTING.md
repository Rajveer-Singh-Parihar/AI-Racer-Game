# Troubleshooting Guide

## Issue: "Warning: Not connected, skipping game state update"

### Cause
This was a race condition where:
1. Server sends `game_state` immediately upon connection
2. Agent's `on_connect` handler hasn't finished setting `self.connected = True` yet
3. `on_game_state` receives the state but sees `connected = False`

### Fix Applied
- Added `first_state_received` flag to handle initial state gracefully
- Use `self.sio.connected` (actual socket status) instead of just `self.connected`
- Be lenient on first state - process it even if flag isn't set yet

## Issue: "packet queue is empty, aborting"

### Cause
This happens when:
1. No events are being exchanged between client and server
2. Connection becomes idle
3. SocketIO aborts the connection

### Why It Happens
- Agent receives initial `game_state` but doesn't send `action` back
- Server waits for action but never receives it
- Connection times out

### Fix Applied
- Agent now sends initial action in `on_connect` handler
- Agent always responds to `game_state` with an `action`
- Better error handling to maintain connection

## How to Verify It's Working

### Expected Output (Agent Terminal):
```
Connecting to server as bot...
✓ Connected to server
✓ Connection established successfully
Waiting for events...
```

### Expected Output (Server Terminal):
```
Client connected
```

### What Should Happen:
1. ✅ Agent connects successfully
2. ✅ Server sends initial game_state
3. ✅ Agent processes state and sends action
4. ✅ Server responds with new game_state
5. ✅ Loop continues indefinitely

## If Still Having Issues

### Check 1: Server Running?
```bash
# Terminal 1
python server.py
# Should see: "Running on http://127.0.0.1:5000"
```

### Check 2: Port Available?
```bash
# Check if port 5000 is in use
netstat -an | findstr :5000  # Windows
lsof -i :5000                 # Mac/Linux
```

### Check 3: Dependencies Installed?
```bash
pip install flask flask-socketio
```

### Check 4: Both Files in Same Directory?
- Make sure `Agent.py` and `server.py` are in the same folder
- Run both from that folder

## Common Errors

### "Connection refused"
- Server is not running
- Start `server.py` first

### "Address already in use"
- Port 5000 is taken
- Close other applications using port 5000
- Or change port in both files

### "Module not found"
- Install dependencies: `pip install -r requirements.txt`

