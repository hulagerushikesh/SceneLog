import numpy as np

from scenelog.colour import BLACK, BLUE, LIGHT, RED, name_colour, vehicle_colour


def pixels(bgr, n=200, bright=None):
    px = np.tile(np.array(bgr, float), (n, 1))
    if bright is not None:
        px[: int(n * 0.3)] = bright
    return px


def test_rules():
    assert name_colour(pixels((100, 90, 80), bright=(230, 230, 230)))[0] == LIGHT
    assert name_colour(pixels((90, 100, 105), bright=(200, 220, 230)))[0] == "beige"
    assert name_colour(pixels((95, 75, 80)))[0] == RED  # maroon with a blue cast
    assert name_colour(pixels((110, 80, 65)))[0] == BLUE
    assert name_colour(pixels((70, 50, 40)))[0] == BLACK


def test_vehicle_colour_pools_pictures_and_handles_tiny_boxes():
    img = np.zeros((100, 100, 3), np.uint8)
    img[:] = (95, 75, 80)
    assert vehicle_colour([(img, (0, 0, 100, 100)), (img, (10, 10, 90, 90))])[0] == RED
    assert vehicle_colour([(img, (0, 0, 2, 2))])[0] == "unknown"
