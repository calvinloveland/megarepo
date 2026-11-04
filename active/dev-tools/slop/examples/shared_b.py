# slop: lang=python n=2
def clamp(value, low, high):
    return max(low, min(value, high))
#: keep value inside the inclusive low..high range
