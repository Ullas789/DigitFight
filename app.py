from flask import Flask, render_template, redirect
from flask_socketio import SocketIO, emit, join_room, leave_room
import uuid
from game_logic import GameSession, validate_number, calculate_feedback

app = Flask(__name__)
app.config['SECRET_KEY'] = 'digitfight_hackathon_key'
socketio = SocketIO(app, cors_allowed_origins="*")

# In-memory storage for game sessions
game_sessions = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/game/<session_id>')
def game(session_id):
    # Check if session exists
    if session_id not in game_sessions:
        return redirect('/')
    return render_template('game.html', session_id=session_id)

# Add a new route to handle rejoining with player_id
@app.route('/game/<session_id>/<player_id>')
def game_with_player(session_id, player_id):
    if session_id not in game_sessions:
        return redirect('/')
    return render_template('game.html', session_id=session_id, player_id=player_id)

@socketio.on('create_game')
def handle_create_game(data):
    session_id = str(uuid.uuid4())[:8].upper()
    player_name = data.get('player_name', 'Player 1')
    
    # Create new game session
    game_sessions[session_id] = GameSession(session_id)
    player_id = game_sessions[session_id].add_player(player_name)
    
    join_room(session_id)
    emit('game_created', {
        'session_id': session_id,
        'player_id': player_id
    })

@socketio.on('join_game')
def handle_join_game(data):
    session_id = data['session_id'].upper()
    player_name = data.get('player_name', 'Player 2')
    
    if session_id not in game_sessions:
        emit('error', {'message': 'Game session not found'})
        return
    
    game = game_sessions[session_id]
    if len(game.players) >= 2:
        emit('error', {'message': 'Game is full'})
        return
    
    player_id = game.add_player(player_name)
    join_room(session_id)
    
    emit('game_joined', {'session_id': session_id, 'player_id': player_id})
    
    # Notify both players that game is ready
    socketio.emit('players_ready', {
        'players': game.get_players_info(),
        'message': 'Both players joined! Set your secret numbers.'
    }, room=session_id)

@socketio.on('rejoin_game')
def handle_rejoin_game(data):
    session_id = data['session_id']
    player_id = data['player_id']
    
    if session_id not in game_sessions:
        emit('error', {'message': 'Game session not found'})
        return
    
    game = game_sessions[session_id]
    
    # Check if player exists in this game
    player_exists = False
    for player in game.players:
        if player['id'] == player_id:
            player_exists = True
            player['connected'] = True
            break
    
    if not player_exists:
        emit('error', {'message': 'Player not found in this game'})
        return
    
    join_room(session_id)
    
    # Send current game state based on status
    if len(game.players) < 2:
        emit('waiting_for_players', {'message': 'Waiting for second player...'})
    elif not game.both_numbers_set():
        emit('players_ready', {
            'players': game.get_players_info(),
            'message': 'Set your secret number to continue'
        })
    else:
        emit('game_start', {
            'message': 'Game in progress',
            'current_turn': game.current_turn,
            'current_player': game.get_current_player_name(),
            'players': game.get_players_info(),
            'guess_history': game.get_guess_history()
        })

@socketio.on('set_number')
def handle_set_number(data):
    session_id = data['session_id']
    player_id = data['player_id']
    number = data['number']
    
    if session_id not in game_sessions:
        emit('error', {'message': 'Game session not found'})
        return
    
    game = game_sessions[session_id]
    
    if not validate_number(number):
        emit('error', {'message': 'Invalid number! Use 4 unique digits.'})
        return
    
    game.set_secret_number(player_id, number)
    
    emit('number_set', {'message': 'Your secret number is set!'})
    
    # Check if both players have set their numbers
    if game.both_numbers_set():
        socketio.emit('game_start', {
            'message': 'Game started! Player 1 goes first.',
            'current_turn': game.current_turn,
            'current_player': game.get_current_player_name(),
            'players': game.get_players_info()
        }, room=session_id)

@socketio.on('make_guess')
def handle_make_guess(data):
    session_id = data['session_id']
    player_id = data['player_id']
    guess = data['guess']
    
    if session_id not in game_sessions:
        emit('error', {'message': 'Game session not found'})
        return
    
    game = game_sessions[session_id]
    
    if not game.is_player_turn(player_id):
        emit('error', {'message': 'Not your turn!'})
        return
    
    if not validate_number(guess):
        emit('error', {'message': 'Invalid guess! Use 4 unique digits.'})
        return
    
    # Calculate feedback
    opponent_number = game.get_opponent_secret_number(player_id)
    feedback = calculate_feedback(guess, opponent_number)
    
    # Add guess to game history
    guess_result = game.add_guess(player_id, guess, feedback)
    
    # Check for winner before switching turn
    if feedback['correct_position'] == 4:
        winner_name = game.get_player_name(player_id)
        game.status = 'finished'
        socketio.emit('game_over', {
            'winner': winner_name,
            'winning_player_id': player_id,
            'message': f'{winner_name} wins! The number was {opponent_number}',
            'guess_history': game.get_guess_history(),
            'secret_number': opponent_number
        }, room=session_id)
        return
    
    # Switch turn
    game.switch_turn()
    
    # Broadcast game update to both players
    socketio.emit('game_update', {
        'guess_history': game.get_guess_history(),
        'current_turn': game.current_turn,
        'current_player': game.get_current_player_name(),
        'last_guess': guess_result,
        'players': game.get_players_info()
    }, room=session_id)

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)