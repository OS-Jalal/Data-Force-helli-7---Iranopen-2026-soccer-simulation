"""Checks of the team controller that run without Webots.

The controller source is published unchanged, so the review findings listed in
docs/TECHNICAL.md are recorded as expected failures instead of being fixed.
"""
import hashlib
import json
import math
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEAM = ROOT / "rcj_soccer_team_yellow"
sys.path.insert(0, str(TEAM))

from data import Data  # noqa: E402
from my_robot import MyRobot  # noqa: E402
from progress import Progress  # noqa: E402
from roles import Roles  # noqa: E402
from utils import get_direction  # noqa: E402


def packet(packet_id, x, y, value):
    return {"id": packet_id, "x": x, "y": y, "value": value}


class FakeDevice:
    """Stands in for every Webots device used by the controller."""

    def __init__(self, name):
        self.name = name
        self.velocities = []
        self.sent = []
        self.queue = []

    def enable(self, period):
        pass

    def setPosition(self, position):
        pass

    def setVelocity(self, velocity):
        self.velocities.append(velocity)

    def getValues(self):
        return [0.0, -0.3, 0.0] if self.name == "gps" else [1.0, 0.0, 0.0]

    def getValue(self):
        return 1000.0

    def send(self, message):
        self.sent.append(json.loads(message))

    def getQueueLength(self):
        return len(self.queue)

    def getString(self):
        return self.queue[0][0]

    def getEmitterDirection(self):
        return self.queue[0][1]

    def getSignalStrength(self):
        return self.queue[0][2]

    def nextPacket(self):
        self.queue.pop(0)


class FakeRobot:
    """Runs a fixed number of control cycles with the ball in view."""

    def __init__(self, name, cycles):
        self.name = name
        self.cycles = cycles
        self.time = 0.0
        self.devices = {}

    def getName(self):
        return self.name

    def getDevice(self, name):
        return self.devices.setdefault(name, FakeDevice(name))

    def getTime(self):
        return self.time

    def step(self, period):
        if self.cycles == 0:
            return -1
        self.cycles -= 1
        self.time += period / 1000.0
        self.devices["supervisor receiver"].queue.append(('{"waiting_for_kickoff": false}', None, None))
        self.devices["ball receiver"].queue.append(("ball", [1.0, 0.0, 0.0], 25.0))
        return 0


class SourceTest(unittest.TestCase):
    def test_published_source_is_unchanged(self):
        lines = (ROOT / "SOURCE_SHA256SUMS.txt").read_text(encoding="utf-8").split("\n")
        entries = [line.split() for line in lines if line.strip()]
        self.assertEqual({name for _, name in entries},
                         {f"rcj_soccer_team_yellow/{path.name}" for path in TEAM.glob("*.py")})
        for digest, name in entries:
            with self.subTest(name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)


class ControlLoopTest(unittest.TestCase):
    def test_every_robot_plays_without_runtime_errors(self):
        for number in (1, 2, 3):
            with self.subTest(robot=f"Y{number}"):
                errors = []
                robot = FakeRobot(f"Y{number}", cycles=50)
                player = MyRobot(robot)
                player._handle_runtime_error = lambda: errors.append(sys.exc_info()[1])
                player.run()
                self.assertEqual(errors, [])
                sent = robot.devices["team emitter"].sent
                ids = {message[0] for message in sent}
                self.assertLessEqual({number, number * 10}, ids)
                self.assertEqual(-1 in ids, number == 3, "only Y3 assigns the roles")
                self.assertTrue(any(robot.devices["left wheel motor"].velocities))

    def test_motors_stop_after_an_error(self):
        robot = FakeRobot("Y1", cycles=0)
        player = MyRobot(robot)
        player.left_motor.setVelocity(5.0)
        player.right_motor.setVelocity(5.0)
        player._last_error_report_time = math.inf  # keep the test output quiet
        player._handle_runtime_error()
        self.assertEqual(player.left_motor.velocities[-1], 0.0)
        self.assertEqual(player.right_motor.velocities[-1], 0.0)

    def test_malformed_team_packet_is_rejected(self):
        player = MyRobot(FakeRobot("Y1", cycles=0))
        self.assertEqual(player.parse_team_msg("[1, 0.1, 0.2, 90]"), packet(1, 0.1, 0.2, 90))
        with self.assertRaises(ValueError):
            player.parse_team_msg("[1, 0.1]")


class DataTest(unittest.TestCase):
    def test_ball_position_from_own_sensor(self):
        data = Data("Y1", 80)
        # Signal strength is 1 / distance^2, so 25 means 0.2 m straight ahead.
        data.process([0.1, -0.3], 0.0, [], [0.0, 1.0, 0.0], 25.0, 1.0)
        self.assertTrue(data.getBallDetect())
        self.assertAlmostEqual(data.getBallDistance(), 0.2)
        x, y = data.getBallPos()
        self.assertAlmostEqual(math.hypot(x - 0.1, y + 0.3), 0.2)

    def test_strongest_teammate_observation_is_used(self):
        data = Data("Y1", 80)
        data.process([0.0, 0.0], 0.0, [packet(20, 0.3, 0.1, 5.0), packet(30, -0.2, 0.4, 40.0)], current_time=1.0)
        self.assertEqual(data.getActiveDetect(), 3)
        self.assertEqual(data.getBallPos(), (-0.2, 0.4))

    def test_old_teammate_observation_expires(self):
        data = Data("Y1", 80)
        data.process([0.0, 0.0], 0.0, [packet(20, 0.3, 0.1, 5.0)], current_time=1.0)
        self.assertTrue(data.getTeamDetect())
        data.process([0.0, 0.0], 0.0, [], current_time=1.0 + Data.BALL_SIGNAL_FRESHNESS_TIMEOUT + 0.1)
        self.assertFalse(data.getTeamDetect())
        self.assertEqual(data.getTeammate1BallState(), "STALE")

    def test_prediction_stays_inside_the_field(self):
        data = Data("Y1", 80)
        for i in range(20):
            data.process([0.0, 0.0], 0.0, [packet(20, 0.03 * i, 0.03 * i, 5.0)], current_time=0.032 * i)
            x, y = data.getBallPredPos()
            self.assertLessEqual(abs(x), 0.63)
            self.assertLessEqual(abs(y), 0.74)

    def test_flipped_teammate_is_reported(self):
        data = Data("Y1", 80)
        data.process([0.0, 0.0], 0.0, [packet(2, 0.3, 0.1, -1)], current_time=1.0)
        self.assertTrue(data.getTeammate1Flipped())


class RolesTest(unittest.TestCase):
    def role_data(self, **flipped):
        positions = {1: (-0.3, 0.1), 2: (0.0, -0.6), 3: (0.3, 0.1)}

        def search(robot, last=False):
            x, y = positions[robot]
            return {"robot_x": x, "robot_y": y, "heading": 0, "ball_x": 0.0, "ball_y": 0.0,
                    "ball_distance": math.hypot(x, y), "detect": True, "flipped": flipped.get(f"y{robot}", False)}
        return types.SimpleNamespace(getStandardSearch=search)

    def test_initial_roles(self):
        self.assertEqual(Roles("Y1").getRoles(), {1: 1, 2: 3, 3: 2})

    def test_roles_are_kept_in_normal_play(self):
        roles = Roles("Y3")
        roles.update(self.role_data())
        self.assertEqual(roles.getRoles(), {1: 1, 2: 3, 3: 2})

    def test_flipped_defender_is_replaced(self):
        roles = Roles("Y3")
        roles.update(self.role_data(y2=True))
        self.assertNotEqual(roles.getRobotToRole(2), 3)
        self.assertEqual(sorted(roles.getRoles().values()), [1, 2, 3])

    @unittest.expectedFailure
    def test_known_finding_receive_roles_returns_nothing(self):
        # TECHNICAL.md, finding 2: the caller expects a true value to refresh the packet age.
        self.assertTrue(Roles("Y1").receiveRoles(1, 3, 2))

    @unittest.expectedFailure
    def test_known_finding_third_role_field(self):
        # TECHNICAL.md, finding 3: Y3 sends a robot number where the receiver expects a role.
        sender, receiver = Roles("Y3"), Roles("Y1")
        sender.roles = {1: 2, 2: 3, 3: 1}
        receiver.receiveRoles(sender.getRobotToRole(1), sender.getRobotToRole(2), sender.getRoleToRobot(3))
        self.assertEqual(receiver.getRoles(), sender.getRoles())


class ProgressTest(unittest.TestCase):
    def feed(self, step):
        progress = Progress("Y1", 20, 20, 0.5, 10, 10, 0.05)
        for i in range(15):
            pos = {"x": step * i, "y": 0.0}
            progress.update({"robot_id": 1, "teammate1_id": 2, "teammate2_id": 3, "robot_pos": pos,
                             "teammate1_pos": pos, "teammate2_pos": pos, "ball_pos": pos})
        return progress.getProgress()

    def test_standing_still_is_detected(self):
        self.assertEqual(self.feed(0.0), {"Y1": True, "Y2": True, "Y3": True, "ball": True})

    def test_moving_is_not_reported(self):
        self.assertEqual(self.feed(0.02), {"Y1": False, "Y2": False, "Y3": False, "ball": False})


class DirectionTest(unittest.TestCase):
    def test_direction(self):
        self.assertEqual([get_direction([0, y, 0]) for y in (0.1, 0.5, -0.5)], [0, 1, -1])


if __name__ == "__main__":
    unittest.main()
