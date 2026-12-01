import random
import math

from pico2d import load_image, load_font, draw_rectangle, get_canvas_width, get_canvas_height

import game_framework
import game_world
import common
import py_trees

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)
BLACKBOARD_NAMESPACE = 'zombie'
BOY_POSITION_KEY = 'boy_position'
PATROL_DESTINATION_KEY = 'patrol_destination'
CHASE_RANGE_METERS = 5.0
CHASE_RANGE_PIXELS = CHASE_RANGE_METERS * PIXEL_PER_METER
ARRIVAL_DISTANCE = 1.0

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

ANIMATION_NAMES = ['Walk', 'Idle']


def _move_towards(zombie, target):
    tx, ty = target
    dx = tx - zombie.x
    dy = ty - zombie.y
    distance = math.hypot(dx, dy)

    if distance <= ARRIVAL_DISTANCE:
        zombie.x, zombie.y = tx, ty
        zombie.state = 'Idle'
        zombie.speed = 0.0
        return py_trees.common.Status.SUCCESS

    zombie.dir = math.atan2(dy, dx)
    zombie.speed = RUN_SPEED_PPS
    zombie.state = 'Walk'
    step = min(zombie.speed * game_framework.frame_time, distance)
    zombie.x += dx / distance * step
    zombie.y += dy / distance * step

    if step >= distance:
        zombie.x, zombie.y = tx, ty
        zombie.state = 'Idle'
        zombie.speed = 0.0
        return py_trees.common.Status.SUCCESS

    return py_trees.common.Status.RUNNING


class CanChaseBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='CanChaseBoy')
        self.zombie = zombie
        self.blackboard = py_trees.blackboard.Client(
            name='CanChaseBoy',
            namespace=BLACKBOARD_NAMESPACE,
        )
        self.blackboard.register_key(
            key=BOY_POSITION_KEY,
            access=py_trees.common.Access.WRITE,
        )
        self.blackboard.register_key(
            key=PATROL_DESTINATION_KEY,
            access=py_trees.common.Access.WRITE,
        )

    def update(self):
        boy = common.boy
        if boy is None:
            self.blackboard.boy_position = None
            return py_trees.common.Status.FAILURE

        if self.zombie.ball_count < boy.ball_count:
            self.blackboard.boy_position = None
            return py_trees.common.Status.FAILURE

        distance = math.hypot(boy.x - self.zombie.x, boy.y - self.zombie.y)
        if distance <= CHASE_RANGE_PIXELS:
            self.blackboard.boy_position = (boy.x, boy.y)
            self.blackboard.patrol_destination = None
            return py_trees.common.Status.SUCCESS

        self.blackboard.boy_position = None
        return py_trees.common.Status.FAILURE


class SetPatrolLocation(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='SetPatrolLocation')
        self.zombie = zombie
        self.blackboard = py_trees.blackboard.Client(
            name='SetPatrolLocation',
            namespace=BLACKBOARD_NAMESPACE,
        )
        self.blackboard.register_key(
            key=PATROL_DESTINATION_KEY,
            access=py_trees.common.Access.WRITE,
        )

    def update(self):
        self.blackboard.patrol_destination = self.zombie.patrol_locations[self.zombie.loc_no]
        return py_trees.common.Status.SUCCESS


class MoveToBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='MoveToBoy')
        self.zombie = zombie
        self.blackboard = py_trees.blackboard.Client(
            name='MoveToBoy',
            namespace=BLACKBOARD_NAMESPACE,
        )
        self.blackboard.register_key(
            key=BOY_POSITION_KEY,
            access=py_trees.common.Access.READ,
        )

    def update(self):
        return _move_towards(self.zombie, self.blackboard.boy_position)

    def terminate(self, new_status):
        if new_status != py_trees.common.Status.RUNNING:
            self.zombie.state = 'Idle'
            self.zombie.speed = 0.0


class MoveToPatrolLocation(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='MoveToPatrolLocation')
        self.zombie = zombie
        self.blackboard = py_trees.blackboard.Client(
            name='MoveToPatrolLocation',
            namespace=BLACKBOARD_NAMESPACE,
        )
        self.blackboard.register_key(
            key=PATROL_DESTINATION_KEY,
            access=py_trees.common.Access.READ,
        )

    def update(self):
        status = _move_towards(self.zombie, self.blackboard.patrol_destination)
        if status == py_trees.common.Status.SUCCESS:
            self.zombie.loc_no = (
                self.zombie.loc_no + 1
            ) % len(self.zombie.patrol_locations)
        return status

    def terminate(self, new_status):
        if new_status != py_trees.common.Status.RUNNING:
            self.zombie.state = 'Idle'
            self.zombie.speed = 0.0


class Zombie:
    images = None
    font = None
    marker_image = None
    blackboard_image = None
    blackboard_font = None

    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                name: [load_image(f'./zombie/{name} ({i}).png') for i in range(1, 11)]
                for name in ANIMATION_NAMES
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.marker_image = load_image('hand_arrow.png')
            Zombie.blackboard_image = load_image('blackboard.png')
            Zombie.blackboard_font = load_font('ENCR10B.TTF', 14)

    def __init__(self, x=None, y=None):
        self.load_images()
        self.x = x if x is not None else random.randint(100, get_canvas_width() - 100)
        self.y = y if y is not None else random.randint(100, get_canvas_height() - 100)
        self.dir = 0.0  # 이동 방향 (라디안)
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0  # 주운 공의 개수

        self.blackboard = py_trees.blackboard.Client(
            name='ZombieDisplay',
            namespace=BLACKBOARD_NAMESPACE,
        )
        self.blackboard.register_key(
            key=BOY_POSITION_KEY,
            access=py_trees.common.Access.READ,
        )
        self.blackboard.register_key(
            key=PATROL_DESTINATION_KEY,
            access=py_trees.common.Access.READ,
        )

        self.patrol_locations = [
            (43, 274),
            (1118, 274),
            (1050, 494),
            (575, 804),
            (235, 991),
            (575, 804),
            (1050, 494),
            (1118, 274),
        ]
        self.loc_no = 0

        chase = py_trees.composites.Sequence(name='ChaseBoy', memory=False)
        chase.add_children([
            CanChaseBoy(self),
            MoveToBoy(self),
        ])
        patrol = py_trees.composites.Sequence(name='Patrol', memory=True)
        patrol.add_children([
            SetPatrolLocation(self),
            MoveToPatrolLocation(self),
        ])
        root = py_trees.composites.Selector(name='ZombieMission', memory=False)
        root.add_children([chase, patrol])
        self.bt = py_trees.trees.BehaviourTree(root)

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        self.bt.tick()

    def draw(self):
        image = Zombie.images[self.state][int(self.frame)]
        if math.cos(self.dir) < 0:  # 왼쪽을 향하고 있으면 좌우 반전
            image.composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            image.draw(self.x, self.y, 100, 100)
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        boy_position = self.blackboard.boy_position
        patrol_destination = self.blackboard.patrol_destination
        if boy_position is not None:
            tx, ty = boy_position
            Zombie.marker_image.draw(tx + 25, ty - 25)
        elif patrol_destination is not None:
            tx, ty = patrol_destination
            Zombie.marker_image.draw(tx + 25, ty - 25)

        boy_value = 'None' if boy_position is None else f'({boy_position[0]:.0f}, {boy_position[1]:.0f})'
        patrol_value = (
            'None'
            if patrol_destination is None
            else f'({patrol_destination[0]:.0f}, {patrol_destination[1]:.0f})'
        )
        Zombie.blackboard_image.draw(200, 910)
        Zombie.blackboard_font.draw(45, 965, 'BLACKBOARD', (255, 255, 255))
        Zombie.blackboard_font.draw(
            45,
            930,
            f'{BOY_POSITION_KEY}: {boy_value}',
            (255, 255, 255),
        )
        Zombie.blackboard_font.draw(
            45,
            905,
            f'{PATROL_DESTINATION_KEY}: {patrol_value}',
            (255, 255, 255),
        )
        draw_rectangle(*self.get_bb())

    # 바운딩 박스: (left, bottom, right, top)
    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1
