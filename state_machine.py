from typing import Callable
from dataclasses import dataclass, field

class State:
    def __init__(self, id: int, name: str):
        self.id = id
        self.name = name
        self.active = False # Wether the state is currently active. Triggers after on_enter and before on_exit.

    def on_enter(self, from_state_id: int) -> None:
        pass

    def on_exit(self, to_state_id: int) -> None:
        pass

    def early_update(self) -> int:
        return self.id

    def update(self) -> int:
        return self.id

    def late_update(self) -> int:
        return self.id

@dataclass
class Transition:
    # Transition from one state to another, with an optional action to perform mid-transition.
    from_state: State
    to_state: State
    action: Callable[[None], None]= field(default=lambda: None)

class FiniteStateMachine:
    def __init__(self, starting_state, transitions: list[Transition]=[]):
        self._current_state = starting_state
        self._target_state_id = starting_state.id
        self._current_state.on_enter(self._current_state.id)
        self._current_state.active = True
        self._transitions = {}
        for transition in transitions:
            self.add_transition(transition.from_state, transition.to_state, transition.action)

    def add_transition(self, from_state: State, to_state: State, action: Callable[[None], None]=None):
        if from_state.id not in self._transitions:
            self._transitions[from_state.id] = []
        self._transitions[from_state.id].append(Transition(from_state, to_state, action))

    def get_current_state(self):
        return self._current_state

    def change_state(self, target_state_id):
        self._target_state_id = target_state_id
        self._update_current_state()

    def early_update(self):
        self._target_state_id = self._current_state.early_update()
        self._update_current_state()

    def update(self):
        self._target_state_id = self._current_state.update()
        self._update_current_state()

    def late_update(self):
        self._target_state_id = self._current_state.late_update()
        self._update_current_state()
    
    def _update_current_state(self):
        if self._current_state.id == self._target_state_id:
            return
        
        # If we get here we need to transition to a new state.
        transition_list = self._transitions.get(self._current_state.id, [])
        for transition in transition_list: # For each transition from the current state.
            if self._target_state_id == transition.to_state.id: # Found good transition.
                self._current_state.active = False
                self._current_state.on_exit(transition.to_state.id)

                if transition.action is not None:
                    transition.action()

                self._current_state = transition.to_state
                self._current_state.on_enter(transition.from_state.id)
                self._current_state.active = True
                return
        
        print(f"Error: No valid transition found from state {self._current_state.name} (ID: {self._current_state.id}) to target state ID {self._target_state_id}. Staying in current state.")