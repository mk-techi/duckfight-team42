"""Team 42 fighter: a tactical sumo commander + the frozen Alpha walker in ONE ONNX graph.

The commander reads the 11 sumo observations (indices 61-71 of the sumo_v1 contract),
decides a velocity command (vx, vy, yaw rate) and feeds it to the pretrained walking
network. Everything is plain ONNX ops: no Python runs during a bout.
"""
import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper


@dataclass
class Params:
    # --- attack
    speed: float = 0.45          # forward command when aligned with the target (m/s)
    turn_gain: float = 2.0
    turn_limit: float = 0.8      # rad/s
    alignment_floor: float = 0.0 # share of forward speed kept when badly aligned
    lat_gain: float = 0.0        # lateral (vy) command per metre of lateral target offset
    lat_max: float = 0.0         # m/s
    flank_gain: float = 0.0      # aim this many metres "behind" the opponent per metre off the push line
    flank_max: float = 0.0       # m
    # --- edge defence
    edge_margin: float = 0.12    # defend when own margin to the ring edge is below this (m)
    push_slack: float = -10.0    # keep attacking if the opponent is this much closer to the edge than me
    ret_omni: float = 0.0        # 1: retreat with an omnidirectional velocity toward the centre while facing the opponent
    ret_speed: float = 0.3       # m/s toward the centre in omni retreat
    # --- v3: never freeze, brake before the edge, finish the push
    turn_in_place: float = 0.0   # >0: yaw rate (rad/s) used when the target is outside the front cone (walker ignores |yaw| < ~1.1)
    cone: float = 0.6            # |ty|/(|tx|+0.1) above which we turn in place instead of walking an arc
    brake_room: float = 0.0      # stop walking forward when the free distance straight ahead to the edge is below this (m)
    push_floor: float = 0.05     # ...but while pushing the opponent out, keep going until only this much room is left (m)
    push_dist: float = 0.22      # opponent closer than this, in front and nearer to the edge than me = I am pushing it out
    # --- v4: opponent on the ground (obs 71 = opponent trunk up-axis . world up)
    down_up: float = -2.0        # opponent counts as fallen below this uprightness (-2 disables the mode)
    down_mode: str = "bulldoze"  # "bulldoze": walk round to the centre side, then push it out slowly; "stand": keep clear
    down_speed: float = 0.35     # forward command while bulldozing (m/s)
    down_flank_gain: float = 2.0
    down_flank_max: float = 0.2
    # --- v5: I am on the ground (projected gravity z, obs 5: -1 upright). A fallen walker that keeps
    # receiving walk commands thrashes and can slide itself out of the ring: send zero instead.
    self_down_gz: float = 2.0    # zero command when gravity z is above this (2 disables)
    # --- walker pose commands (constant)
    head: list = field(default_factory=lambda: [0.0] * 4)
    body: list = field(default_factory=lambda: [0.0] * 6)
    # --- debug: constant command override (walker probing)
    const_cmd: list | None = None


class G:
    def __init__(self):
        self.nodes, self.inits, self.k = [], [], 0

    def _name(self, base):
        self.k += 1
        return f"sumo/{base}_{self.k}"

    def const(self, value, dtype=np.float32):
        arr = np.asarray(value, dtype=dtype)
        if arr.ndim == 0:
            arr = arr.reshape(1, 1)
        name = self._name("c")
        self.inits.append(numpy_helper.from_array(arr, name))
        return T(self, name)

    def op(self, op, *inputs, **attrs):
        name = self._name(op.lower())
        self.nodes.append(helper.make_node(op, [i.n for i in inputs], [name], **attrs))
        return T(self, name)


class T:
    def __init__(self, g, n):
        self.g, self.n = g, n

    def _w(self, o):
        return o if isinstance(o, T) else self.g.const(float(o))

    def __add__(self, o): return self.g.op("Add", self, self._w(o))
    __radd__ = __add__
    def __sub__(self, o): return self.g.op("Sub", self, self._w(o))
    def __rsub__(self, o): return self.g.op("Sub", self._w(o), self)
    def __mul__(self, o): return self.g.op("Mul", self, self._w(o))
    __rmul__ = __mul__
    def __truediv__(self, o): return self.g.op("Div", self, self._w(o))
    def __neg__(self): return self.g.op("Neg", self)
    def lt(self, o): return self.g.op("Less", self, self._w(o))
    def gt(self, o): return self.g.op("Greater", self, self._w(o))
    def abs(self): return self.g.op("Abs", self)
    def sqrt(self): return self.g.op("Sqrt", self)
    def min(self, o): return self.g.op("Min", self, self._w(o))
    def max(self, o): return self.g.op("Max", self, self._w(o))
    def clip(self, lo, hi): return self.max(lo).min(hi)
    def __and__(self, o): return self.g.op("And", self, o)
    def __or__(self, o): return self.g.op("Or", self, o)
    def __invert__(self): return self.g.op("Not", self)


def where(cond, a, b):
    g = cond.g
    a = a if isinstance(a, T) else g.const(float(a))
    b = b if isinstance(b, T) else g.const(float(b))
    return g.op("Where", cond, a, b)


def steer(tx, ty, p: Params):
    """Yaw rate and forward speed toward a target given in the robot's own yaw frame."""
    ratio = ty / (tx.abs() + 0.1)
    turn = (ratio * p.turn_gain).clip(-p.turn_limit, p.turn_limit)
    behind = tx.lt(0.0)
    dist = (tx * tx + ty * ty + 1e-8).sqrt()
    forward = where(behind, 0.0, (tx / dist).clip(p.alignment_floor, 1.0) * p.speed)
    if p.turn_in_place > 0:
        # The frozen walker stands still for small commands (measured dead zone: forward <= 0.2 m/s,
        # |yaw| <= 1.0 rad/s). Outside the front cone we therefore spin on the spot with a command
        # that is clearly above the dead zone, instead of a weak yaw that the walker ignores.
        spin = behind | ratio.abs().gt(p.cone)
        side = where(ty.lt(0.0), -p.turn_in_place, p.turn_in_place)
        return where(spin, 0.0, forward), where(spin, side, turn)
    turn = where(behind, where(ty.lt(0.0), -p.turn_limit, p.turn_limit), turn)
    return forward, turn


def commander(g: G, obs, p: Params):
    if p.const_cmd is not None:
        return [g.const(v) for v in p.const_cmd]
    ox, oy = obs(61), obs(62)          # opponent, own yaw frame
    cx, cy = obs(67), obs(68)          # ring centre, own yaw frame
    margin = obs(69)                   # radius - own distance from centre
    d_c = (cx * cx + cy * cy + 1e-8).sqrt()
    rx, ry = ox - cx, oy - cy          # opponent relative to the centre
    d_r = (rx * rx + ry * ry + 1e-8).sqrt()
    ux, uy = rx / d_r, ry / d_r        # outward radial direction at the opponent = shortest way out
    opp_margin = margin + d_c - d_r    # opponent's own margin to the edge

    # Attack: aim slightly on the centre side of the opponent so the push goes radially outward.
    off_line = (ox * uy - oy * ux).abs()
    flank = (off_line * p.flank_gain).min(p.flank_max) * (d_r / 0.1).min(1.0)
    down = obs(71).lt(p.down_up)       # a fallen duck does not get up: it is dead weight to push out
    if p.down_up > -1.5 and p.down_mode == "bulldoze":
        flank_down = (off_line * p.down_flank_gain).min(p.down_flank_max) * (d_r / 0.1).min(1.0)
        flank = where(down, flank_down, flank)
    tx, ty = ox - flank * ux, oy - flank * uy
    vx_a, wz_a = steer(tx, ty, p)
    vy_a = (ty * p.lat_gain).clip(-p.lat_max, p.lat_max)
    if p.down_up > -1.5:
        if p.down_mode == "bulldoze":
            vx_a = where(down, vx_a * (p.down_speed / p.speed), vx_a)
        else:
            vx_a, wz_a = where(down, 0.0, vx_a), where(down, 0.0, wz_a)

    # Edge defence: only when I am the one in danger (opponent is not closer to the edge than me).
    danger = margin.lt(p.edge_margin) & (opp_margin + p.push_slack).gt(margin)
    vx_r, wz_r = steer(cx, cy, p)      # classic: turn toward the centre and walk
    if p.ret_omni > 0.5:               # omnidirectional: step toward the centre, keep facing the opponent
        _, wz_r = steer(ox, oy, p)
        vx_r, vy_r = cx / d_c * p.ret_speed, cy / d_c * p.ret_speed
    else:
        vy_r = g.const(0.0)
    vx, vy, wz = where(danger, vx_r, vx_a), where(danger, vy_r, vy_a), where(danger, wz_r, wz_a)
    if p.brake_room > 0:
        # Free distance straight ahead before my trunk crosses the ring edge.
        radius = margin + d_c
        room = cx + (radius * radius - cy * cy).max(0.0).sqrt()
        d_o = (ox * ox + oy * oy + 1e-8).sqrt()
        pushing = ox.gt(0.0) & d_o.lt(p.push_dist) & (oy.abs() / (ox + 0.02)).lt(0.8) & opp_margin.lt(margin)
        limit = where(pushing, p.push_floor, p.brake_room)
        vx = where(room.lt(limit), 0.0, vx)
    if p.self_down_gz < 1.5:
        fallen = obs(5).gt(p.self_down_gz)
        vx, vy, wz = where(fallen, 0.0, vx), where(fallen, 0.0, vy), where(fallen, 0.0, wz)
    return [vx, vy, wz]


def compose(walker: Path, output: Path, p: Params, name: str = "team42-never-freeze"):
    model = onnx.load(walker, load_external_data=True)
    onnx.external_data_helper.convert_model_from_external_data(model)
    shape = [d.dim_value for d in model.graph.input[0].type.tensor_type.shape.dim]
    if shape != [1, 61]:
        raise ValueError("The embedded walker must accept [1,61]")
    model = onnx.compose.add_prefix(model, "walker/")
    g = G()
    observation = T(g, "observation")

    def obs(i):
        return g.op("Gather", observation, g.const([i], np.int64), axis=1)

    vx, vy, wz = commander(g, obs, p)
    proprio = g.op("Gather", observation, g.const(list(range(48)), np.int64), axis=1)
    pose = g.const(np.asarray([list(p.head) + list(p.body)], dtype=np.float32))
    g.nodes.append(
        helper.make_node(
            "Concat", [proprio.n, vx.n, vy.n, wz.n, pose.n], [model.graph.input[0].name], axis=1
        )
    )
    walker_nodes = list(model.graph.node)
    del model.graph.node[:]
    model.graph.node.extend(g.nodes + walker_nodes)
    model.graph.initializer.extend(g.inits)
    del model.graph.input[:]
    model.graph.input.append(helper.make_tensor_value_info("observation", TensorProto.FLOAT, [1, 72]))
    metadata = {item.key: item.value for item in model.metadata_props}
    metadata.update(duckfight_contract="sumo_v1", commander=name, walking_policy=Path(walker).name)
    metadata["commander_parameters"] = json.dumps(asdict(p), sort_keys=True)
    helper.set_model_props(model, metadata)
    onnx.checker.check_model(model)
    output.parent.mkdir(parents=True, exist_ok=True)
    onnx.save_model(model, output, save_as_external_data=False)
    return output


if __name__ == "__main__":
    from common import ALPHA

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--params", type=Path, required=True, help="JSON file with commander parameters")
    ap.add_argument("--walker", type=Path, default=ALPHA)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    print(compose(a.walker, a.output, Params(**json.loads(a.params.read_text()))))


def compose_debug(p: Params, output: Path):
    """Commander only: [1,72] observation -> [1,3] (vx, vy, yaw rate). For inspection and tests."""
    g = G()
    observation = T(g, "observation")

    def obs(i):
        return g.op("Gather", observation, g.const([i], np.int64), axis=1)

    vx, vy, wz = commander(g, obs, p)
    g.nodes.append(helper.make_node("Concat", [vx.n, vy.n, wz.n], ["command"], axis=1))
    graph = helper.make_graph(
        g.nodes, "commander",
        [helper.make_tensor_value_info("observation", TensorProto.FLOAT, [1, 72])],
        [helper.make_tensor_value_info("command", TensorProto.FLOAT, [1, 3])], g.inits)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)])
    model.ir_version = 9
    onnx.checker.check_model(model)
    onnx.save_model(model, output)
    return output


def params_of(path: Path) -> Params:
    meta = {m.key: m.value for m in onnx.load(path).metadata_props}
    return Params(**json.loads(meta["commander_parameters"]))
