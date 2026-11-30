from ctypes import ArgumentError
from itertools import permutations

from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.ai.BoardFeatures import BoardFeatures
from ocd_lib.ai.Genome import Genome
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StatePlayer import StatePlayer

# Une action refusée par l'état (ArgumentError) ou par ses règles (IActionError)
REFUSED_ACTION = (ArgumentError, IActionError)


class TurnPlanner:
    """
    The decisions of a trained bot: which dice where, which moves and attacks, which reward.
    The turn is planned by playing it in advance on copies of the game (beam search), and the
    boards are scored with the genome weights. Same algorithm as the training (test_ia).

    Attributes:
        genome (Genome): The weights the bot plays with.
        features (BoardFeatures): The vectors scored by the weights.

    Methods:
        possible_actions(game: GameManager, player: int = 0) -> list[IAction]:
            The actions the bot considers in the current state.
        choose_dice(self, game: GameManager) -> tuple[IAction | None, list[IAction]]:
            The dice assignment whose turn ends best, and the plan of that turn.
        plan_turn(self, game: GameManager) -> list[IAction]:
            The moves and attacks of the turn.
        choose_reward(self, game: GameManager) -> IAction | None:
            The reward chosen at the end of a level.
        room_cleared(game: GameManager) -> bool:
            Whether every monster of the current map is dead.
    """

    BEAM_WIDTH = 8
    # Meilleures fins de tour notées après la riposte des monstres
    RIPOSTE_FINALISTS = 12
    MAX_TURN_ACTIONS = 4
    # Note d'une salle vidée (plus les PV restants) et d'un joueur mort après la riposte
    CLEARED_SCORE = 1e6
    DEATH_SCORE = -1e6
    # Taille au-delà de laquelle les notes mémorisées sont oubliées
    MEMORY_SIZE = 20_000

    def __init__(self, genome: Genome) -> None:
        """
        Create the decisions of a bot.

        Args:
            genome (Genome): The weights the bot plays with.
        """
        self.genome = genome
        self.features = BoardFeatures(genome.features)
        self._riposte_scores: dict[tuple[object, ...], float] = {}

    @staticmethod
    def possible_actions(game: GameManager, player: int = 0) -> list[IAction]:
        """
        The actions the bot considers in the current state: the dice assignments, the moves and
        attacks of the turn, or the rewards of the end of the level.

        Args:
            game (GameManager): The game.
            player (int): The index of the player. Default: 0

        Returns:
            list[IAction]: The actions, empty in the other states.
        """
        current_map = game.board.current_map
        if current_map is None or player >= len(current_map.players):
            return []
        entity = current_map.players[player]
        state = game.state
        actions: list[IAction] = []

        if isinstance(state, StateAssignDice):
            # Deux dés de même valeur donnent la même assignation : une seule est gardée
            dices = tuple(entity.dices)
            seen: set[tuple[int, int, int]] = set()
            for move_die, attack_die, defense_die in permutations((0, 1, 2)):
                values = (dices[move_die], dices[attack_die], dices[defense_die])
                if values in seen:
                    continue
                seen.add(values)
                actions.append(AssignDiceAction(player, move_die, attack_die, defense_die))

        elif isinstance(state, StatePlayer):
            for (x, y), cost in VerifManager.reachable_tiles(entity, current_map).items():
                if cost > 0 and (x, y) != (entity.posx, entity.posy):
                    actions.append(MoveAction(player, x, y))
            for index, monster in enumerate(current_map.monsters):
                if (
                    monster.hp > 0
                    and entity.attack_total >= monster.defense
                    and VerifManager.is_in_range(entity, monster, current_map)
                ):
                    actions.append(AttackAction(player, index))

        elif isinstance(state, StateEndLvl):
            if entity.hp < entity.max_hp:
                actions.append(RewardHpAction(player))
            actions += [
                RewardStatAction(player, move=1),
                RewardStatAction(player, attack=1),
                RewardStatAction(player, defense=1),
                RewardStatAction(player, range=1),
            ]
        return actions

    def choose_dice(self, game: GameManager) -> tuple[IAction | None, list[IAction]]:
        """
        Try every dice assignment: plan its turn, let the monsters answer, and keep the one
        that ends best. The plan found is the one to play for this turn.

        Args:
            game (GameManager): The game, in the dice assignment state.

        Returns:
            tuple[IAction | None, list[IAction]]: The assignment (None if none is allowed)
                and the moves and attacks of its turn.
        """
        best_action: IAction | None = None
        best_plan: list[IAction] = []
        best_score = -float("inf")
        for action in self.possible_actions(game):
            try:
                copy = game.copy_for_simulation()
                copy.execute(action)
                copy.next()  # StatePlayer
                plan = self.plan_turn(copy)
                for step in plan:
                    copy.execute(step)
            except REFUSED_ACTION:
                continue
            if self.room_cleared(copy):
                score = self.CLEARED_SCORE + copy.board.players[0].hp
            else:
                score = self._score_after_riposte(copy)
            if score > best_score:
                best_score, best_action, best_plan = score, action, plan
        return best_action, best_plan

    def plan_turn(self, game: GameManager) -> list[IAction]:
        """
        Find the moves and attacks of the turn: the sequences are explored by beam search with
        the quick score of each board, then the best ends are scored after the monsters answer.
        A sequence that clears the room is played at once.

        Args:
            game (GameManager): The game, in the player state. It is not changed.

        Returns:
            list[IAction]: The actions to play, in order (maybe empty).
        """
        game = game.copy_for_simulation()
        visited: set[tuple[object, ...]] = set()
        start_score = self._quick_score(game)
        beam: list[tuple[float, GameManager, list[IAction]]] = [(start_score, game, [])]
        ends: list[tuple[float, GameManager, list[IAction]]] = [(start_score, game, [])]

        for _ in range(self.MAX_TURN_ACTIONS):
            candidates: list[tuple[float, GameManager, list[IAction]]] = []
            for _, current, sequence in beam:
                if self.room_cleared(current):
                    continue
                for action in self.possible_actions(current):
                    # Deux déplacements de suite reviennent à un seul
                    if sequence and isinstance(sequence[-1], MoveAction) and isinstance(action, MoveAction):
                        continue
                    try:
                        following = current.copy_for_simulation()
                        following.execute(action)
                        key = self._sequence_key(following.board)
                        if key in visited:
                            continue
                        visited.add(key)
                        score = self._quick_score(following)
                    except REFUSED_ACTION:
                        continue
                    new_sequence = [*sequence, action]
                    if self.room_cleared(following):
                        return new_sequence
                    candidates.append((score, following, new_sequence))
            if not candidates:
                break
            candidates.sort(key=lambda item: item[0], reverse=True)
            beam = candidates[: self.BEAM_WIDTH]
            ends.extend(beam)

        ends.sort(key=lambda item: item[0], reverse=True)
        best_plan: list[IAction] = []
        best_score = -float("inf")
        for _, end, sequence in ends[: self.RIPOSTE_FINALISTS]:
            score = self._score_after_riposte(end)
            if score > best_score:
                best_score, best_plan = score, sequence
        return best_plan

    def choose_reward(self, game: GameManager) -> IAction | None:
        """
        Try every reward of the end of the level and keep the best scored one.

        Args:
            game (GameManager): The game, in the end of level state.

        Returns:
            IAction | None: The reward, None if none is allowed.
        """
        best_action: IAction | None = None
        best_score = -float("inf")
        for action in self.possible_actions(game):
            try:
                copy = game.copy_for_simulation()
                copy.execute(action)
                score = self._dot(self.genome.reward_weights, self.features.reward_vector(copy.board))
            except REFUSED_ACTION:
                continue
            if score > best_score:
                best_score, best_action = score, action
        return best_action

    # ------------------------------------------------------------------
    # Notes des plateaux
    # ------------------------------------------------------------------

    def _quick_score(self, game: GameManager) -> float:
        """Score of the board as it is, without the answer of the monsters."""
        return self._dot(self.genome.action_weights, self.features.action_vector(game.board))

    def _score_after_riposte(self, game: GameManager) -> float:
        """Score of the board once the monsters have moved and hit (DEATH_SCORE if the player dies)."""
        key = (type(game.state), *self._board_key(game.board))
        known = self._riposte_scores.get(key)
        if known is not None:
            return known
        copy = game.copy_for_simulation()
        if isinstance(copy.state, StatePlayer):
            copy.next()  # StateMonster : les monstres bougent et frappent
        dead = isinstance(copy.state, StateGameOver) or not copy.board.players or copy.board.players[0].hp <= 0
        score = self.DEATH_SCORE if dead else self._quick_score(copy)
        if len(self._riposte_scores) >= self.MEMORY_SIZE:
            self._riposte_scores.clear()
        self._riposte_scores[key] = score
        return score

    @staticmethod
    def _dot(weights: tuple[float, ...], vector: list[float]) -> float:
        return sum(w * x for w, x in zip(weights, vector))

    @staticmethod
    def room_cleared(game: GameManager) -> bool:
        """Whether every monster of the current map is dead (the level is won)."""
        current_map = game.board.current_map
        return current_map is not None and all(m.hp <= 0 for m in current_map.monsters)

    @staticmethod
    def _sequence_key(board: Board) -> tuple[object, ...]:
        """What makes two sequences of the turn lead to the same board."""
        player = board.players[0]
        monsters = () if board.current_map is None else tuple(m.hp for m in board.current_map.monsters)
        return (player.posx, player.posy, player.move_total, player.attack_total, monsters)

    @staticmethod
    def _board_key(board: Board) -> tuple[object, ...]:
        """Everything the scores read on a board."""
        p = board.players[0]
        monsters = () if board.current_map is None else tuple((m.posx, m.posy, m.hp) for m in board.current_map.monsters)
        return (
            board.current_map_index, p.posx, p.posy, p.hp, p.max_hp, p.move, p.attack, p.defense,
            p.range, p.move_total, p.attack_total, p.defense_total, p.range_total, monsters,
        )
