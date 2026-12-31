"""Use cases: one file per use case, rules only. Add a new one by writing a UseCase subclass and listing it here."""
from .fe_op_01_intrusion import Intrusion
from .fe_op_09_proximity import Proximity
from .fe_op_10_speeding import Speeding
from .fe_op_11_wrong_direction import WrongDirection
from .fe_op_14_stopped_vehicle import StoppedVehicle
from .fe_op_03_lift_zone import LiftZone
from .fe_op_27_dg_zone import DangerousGoodsZone
from .fe_op_46_failure_to_stop import FailureToStop
from .fe_ps_01_ppe import PPE
from .fe_ps_10_phone_use import PhoneUse
from .fe_ps_18_walkway import WalkwayNotUsed
from .fe_sc_01_line_crossing import LineCrossing
from .fe_pv_01_fire_smoke import FireSmoke

# in the order of the 28 Dec 2026 list
REGISTRY = {cls.META['id']: cls for cls in (Proximity, Intrusion, PPE, WalkwayNotUsed, LiftZone, LineCrossing,
                                            FireSmoke, WrongDirection, Speeding, PhoneUse, DangerousGoodsZone,
                                            FailureToStop, StoppedVehicle)}


def create(usecase_id, settings=None, zones=None, ground=None):
    """ground: the camera's fitted ground params (usecases/ground.py), needed by rules that measure in metres."""
    return REGISTRY[usecase_id](settings, zones, ground)


def catalogue():
    return [cls.META for cls in REGISTRY.values()]
