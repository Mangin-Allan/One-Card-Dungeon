from Abc_player import PlayerAbs

class PlayerBase(PlayerAbs):
    def __init__(self, pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, moveTotal: int, attackTotal: int, defenseTotal: int):
        
        super().__init__(pv=pv, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy, moveTotal=moveTotal, attackTotal=attackTotal, defenseTotal=defenseTotal)

    def skill(self):
        return None