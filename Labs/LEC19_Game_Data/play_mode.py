import os
import pickle

from pico2d import *
import game_world
import game_framework
import common

from ball import Ball
from boy import Boy
from ground import Ground
from zombie import Zombie

SAVE_PATH = os.path.join(os.path.dirname(__file__), 'saved_game.pickle')
SAVE_MESSAGE_DURATION = 2.0
save_font = None
save_message_remaining = 0.0


def save_current_state():
    world_state = []
    for layer in game_world.world:
        saved_layer = []
        for obj in layer:
            if isinstance(obj, Ground):
                saved_obj = {'type': 'ground'}
            elif isinstance(obj, Ball):
                saved_obj = {
                    'type': 'ball',
                    'x': obj.x,
                    'y': obj.y,
                    'radius': obj.radius,
                }
            elif isinstance(obj, Boy):
                saved_obj = {
                    'type': 'boy',
                    'x': obj.x,
                    'y': obj.y,
                    'frame': obj.frame,
                    'xdir': obj.xdir,
                    'ydir': obj.ydir,
                    'face_dir': obj.face_dir,
                    'pressed_keys': list(obj.pressed_keys),
                    'ball_count': obj.ball_count,
                    'state': obj.state,
                }
            elif isinstance(obj, Zombie):
                saved_obj = {
                    'type': 'zombie',
                    'name': obj.name,
                    'x': obj.x,
                    'y': obj.y,
                    'size': obj.size,
                    'loc_no': obj.loc_no,
                    'dir': obj.dir,
                    'frame': obj.frame,
                    'state': obj.state,
                    'ball_count': obj.ball_count,
                    'tx': obj.tx,
                    'ty': obj.ty,
                    'target': obj.blackboard.target,
                }
            else:
                raise TypeError(
                    f'Cannot save unsupported game object: {type(obj).__name__}'
                )
            saved_layer.append(saved_obj)
        world_state.append(saved_layer)

    with open(SAVE_PATH, 'wb') as save_file:
        pickle.dump(world_state, save_file)


def handle_events():
    global save_message_remaining
    event_list = get_events()
    for event in event_list:
        if event.type == SDL_QUIT:
            game_framework.quit()
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_s:
            save_current_state()
            save_message_remaining = SAVE_MESSAGE_DURATION
        else:
            common.boy.handle_event(event)


def init():
    global save_font, save_message_remaining
    save_font = load_font('ENCR10B.TTF', 30)
    save_message_remaining = 0.0


def pause():
    common.boy.pause()


def resume():
    pass


def finish():
    game_world.clear()
    common.boy = None


def update():
    global save_message_remaining
    save_message_remaining = max(
        0.0, save_message_remaining - game_framework.frame_time
    )
    game_world.update()
    game_world.handle_collisions()  # 모든 객체를 움직인 다음 충돌을 검사한다.


def render():
    clear_canvas()
    game_world.render()
    if save_message_remaining > 0.0:
        save_font.draw(
            get_canvas_width() // 2,
            get_canvas_height() - 50,
            'Game Saved!',
            (0, 255, 0),
        )
    update_canvas()
