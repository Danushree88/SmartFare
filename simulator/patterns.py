import random

RUSH_HOURS = [8, 9, 17, 18, 19]
ZONES = ["A", "B", "C", "D"]

def getDemandScore(hour: int, isRaining: bool) -> float:
    if hour in RUSH_HOURS:
        baseScore = round(random.uniform(1.6, 2.2), 2)
    else:
        baseScore = round(random.uniform(0.8, 1.4), 2)
    rainBonus = round(random.uniform(0.2, 0.4), 2) if isRaining else 0.0
    return round(baseScore + rainBonus, 2)

def getDriverCount(hour: int) -> int:
    if hour in RUSH_HOURS:
        return random.randint(2, 8)    
    return random.randint(8, 35)      

def shouldRain(hour: int) -> bool:
    # 30% chance of rain anytime, higher in evening
    if hour in [17, 18, 19]:
        return random.random() < 0.6
    return random.random() < 0.3