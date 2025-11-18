import uuid
import time


class GameSession:
    def __init__(self, session_id):
        self.session_id = session_id
        self.players = []
        self.secret_numbers = {}
        self.guesses = []
        self.current_turn = None
        self.status = "waiting"  # waiting, playing, finished
        self.created_at = time.time()
        self.finished_at = None

    def add_player(self, name):
        player_id = str(uuid.uuid4())
        player = {
            'id': player_id,
            'name': name,
            'connected': True,
            'secret_number_set': False
        }
        self.players.append(player)
        
        # Set first player's turn
        if len(self.players) == 1:
            self.current_turn = player_id
            
        return player_id

    def get_players_info(self):
        return [{'id': p['id'], 'name': p['name'], 'connected': p['connected']} for p in self.players]

    def set_secret_number(self, player_id, number):
        self.secret_numbers[player_id] = number
        # Mark player as having set their number
        for player in self.players:
            if player['id'] == player_id:
                player['secret_number_set'] = True
                break

    def both_numbers_set(self):
        return len(self.secret_numbers) == 2

    def is_player_turn(self, player_id):
        return self.current_turn == player_id

    def switch_turn(self):
        # Find the other player
        for player in self.players:
            if player['id'] != self.current_turn:
                self.current_turn = player['id']
                break

    def get_opponent_secret_number(self, player_id):
        for pid, number in self.secret_numbers.items():
            if pid != player_id:
                return number
        return None

    def get_player_name(self, player_id):
        for player in self.players:
            if player['id'] == player_id:
                return player['name']
        return "Unknown"

    def get_current_player_name(self):
        return self.get_player_name(self.current_turn)

    def add_guess(self, player_id, guess, feedback):
        guess_data = {
            'player_id': player_id,
            'player_name': self.get_player_name(player_id),
            'guess': guess,
            'feedback': feedback,
            'timestamp': time.time(),
            'turn_number': len(self.guesses) + 1
        }
        self.guesses.append(guess_data)
        return guess_data

    def get_guess_history(self):
        return self.guesses


def validate_number(number):
    """Validate that the number is exactly 4 unique digits"""
    if not number or len(number) != 4:
        return False
    
    if not number.isdigit():
        return False
    
    # Check all digits are unique
    if len(set(number)) != 4:
        return False
    
    return True


def calculate_feedback(guess, secret):
    """Calculate feedback for a guess against the secret number"""
    correct_positions = 0
    correct_digits = 0
    
    # Count correct positions
    for i in range(4):
        if guess[i] == secret[i]:
            correct_positions += 1
    
    # Count correct digits (including those in correct positions)
    guess_set = set(guess)
    secret_set = set(secret)
    correct_digits = len(guess_set.intersection(secret_set))
    
    return {
        'correct_digits': correct_digits,
        'correct_position': correct_positions
    }