import math


GRIPPER_CLAWS_LENGTH = 0.1
GRIPPER_SIGNAL = "BaxterGripperWithGUI__44___close"

# Safe heights
LIFT_HEIGHT = 0.12
MID_HEIGHT = 0.70
MID_Y_OFFSET = 0.2


def move_to_target(target_handle, target_pos, target_ori=None, speed=0.008):
    if target_ori is not None:
        sim.setObjectOrientation(target_handle, -1, target_ori)
    
    while True:
        current_pos = sim.getObjectPosition(target_handle, -1)
        to_target = [target_pos[i] - current_pos[i] for i in range(3)]
        dist = math.sqrt(sum(x*x for x in to_target))
        
        if dist <= 0.001:
            break
            
        step = min(speed, dist)
        direction = [x / dist for x in to_target]
        new_pos = [current_pos[i] + step * direction[i] for i in range(3)]
        
        sim.setObjectPosition(target_handle, -1, new_pos)
        sim.wait(0.01)


def get_above_pos(pos, height_offset):
    return [pos[0], pos[1], pos[2] + height_offset]


def move_cube_to_target(target_handle, gripper_signal, gripper_claws_length, 
                       cube_handle, target_place_handle):
    cube_pos = sim.getObjectPosition(cube_handle, -1)
    cube_ori = sim.getObjectOrientation(cube_handle, -1)
    start_pos = sim.getObjectPosition(target_handle, -1)
    
    mid_pick = [
        (cube_pos[0] + start_pos[0]) / 2,
        (cube_pos[1] + start_pos[1]) / 2 + MID_Y_OFFSET,
        MID_HEIGHT
    ]
    move_to_target(target_handle, mid_pick, cube_ori)
    sim.wait(1.0)
    
    above_cube = get_above_pos(cube_pos, gripper_claws_length + 0.1)
    move_to_target(target_handle, above_cube, cube_ori)
    
    pick_pos = get_above_pos(cube_pos, gripper_claws_length)
    move_to_target(target_handle, pick_pos, cube_ori)
    
    sim.setInt32Signal(gripper_signal, 1)
    sim.wait(2.5)
    
    lift_pos = sim.getObjectPosition(target_handle, -1)
    lift_pos[2] += LIFT_HEIGHT
    move_to_target(target_handle, lift_pos)
    
    target_pos = sim.getObjectPosition(target_place_handle, -1)
    mid_place = [
        (cube_pos[0] + target_pos[0]) / 2,
        (cube_pos[1] + target_pos[1]) / 2 + MID_Y_OFFSET,
        MID_HEIGHT
    ]
    move_to_target(target_handle, mid_place)
    
    above_place = get_above_pos(target_pos, gripper_claws_length + 0.2)
    move_to_target(target_handle, above_place)
    
    place_pos = get_above_pos(target_pos, gripper_claws_length+target_pos[2]+0.01)
    move_to_target(target_handle, place_pos) 
    
    sim.setInt32Signal(gripper_signal, 0)
    sim.wait(2.0)
    
    back_pos = get_above_pos(place_pos, 0.15)
    move_to_target(target_handle, back_pos)
    
    move_to_target(target_handle, start_pos)
    sim.wait(1.0)


# ====================== Script Entry Points ======================
def sysCall_init():
    sim = require('sim')
    
    self.target = sim.getObject('/IRB140/link1_visible/manipulationSphereBase/manipulationSphere')
    
    self.cube = sim.getObject('/DummyL/Cuboid')
    self.cylinder1 = sim.getObject('/DummyL/Cylinder[0]')
    self.cylinder2 = sim.getObject('/DummyL/Cylinder[1]')
    
    self.gripperSignal = GRIPPER_SIGNAL
    self.gripperClawsLength = GRIPPER_CLAWS_LENGTH


def sysCall_thread():
    sim = require('sim')
    
    move_cube_to_target(self.target, self.gripperSignal, self.gripperClawsLength, self.cube, self.cylinder1)
    
    sim.wait(2.0)
    
    move_cube_to_target(self.target, self.gripperSignal, self.gripperClawsLength, self.cube, self.cylinder2)