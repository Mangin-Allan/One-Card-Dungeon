from models.entities.AbcPlayer import AbcPlayer


class PlayerBase(AbcPlayer):
    def __init__(self, pv: int, max_pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        
        super().__init__(pv=pv, max_pv=max_pv, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy, move_total=move_total, attack_total=attack_total, defense_total=defense_total)

    def skill(self):
        return None