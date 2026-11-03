from models.entities.AbcPlayer import AbcPlayer


class PlayerBase(AbcPlayer):
    def __init__(self, pv: int, max_pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, moveTotal: int, attackTotal: int, defenseTotal: int):
        
        super().__init__(pv=pv, move=move, max_pv=max_pv, attack=attack, defense=defense, range=range, posx=posx, posy=posy, moveTotal=moveTotal, attackTotal=attackTotal, defenseTotal=defenseTotal)

    def skill(self):
        return None