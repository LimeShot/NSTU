import math

cube = None
target = None
dest = {}
vacuumSignalName = ""
vacuumdist = 0.0
cube_half_size = 0.05
box_half_height = 0.05
insert_depth = 0.08
GRAB_SIDE = '-X'
RELEASE_SIDE = '+X'
intermediate_pos = [0.32, 0.1, 0.650]

NORMALS = {
    '+X': [1, 0, 0], '-X': [-1, 0, 0],
    '+Y': [0, 1, 0], '-Y': [0, -1, 0],
}

def rotate_vector_by_euler(v_local, yaw, pitch, roll):
    cy = math.cos(yaw); sy = math.sin(yaw)
    cp = math.cos(pitch); sp = math.sin(pitch)
    cr = math.cos(roll); sr = math.sin(roll)
    
    x, y, z = v_local
    xw = x * (cy * cp) + y * (cy * sp * sr - sy * cr) + z * (cy * sp * cr + sy * sr)
    yw = x * (sy * cp) + y * (sy * sp * sr + cy * cr) + z * (sy * sp * cr - cy * sr)
    zw = x * (-sp) + y * (cp * sr) + z * (cp * cr)
    return [xw, yw, zw]

def yaw_pitch_roll_to_alpha_beta_gamma(yaw, pitch, roll):
    return sim.yawPitchRollToAlphaBetaGamma(yaw, pitch, roll)

def alpha_beta_gamma_to_yaw_pitch_roll(alpha, beta, gamma):
    return sim.alphaBetaGammaToYawPitchRoll(alpha, beta, gamma)

def get_orientation_z_looking_at_normal(direction_world):
    norm = math.sqrt(sum(v * v for v in direction_world))
   
    z_axis = [v / norm for v in direction_world]
    up_hint = [0, 0, 1]
   
    dot = sum(up_hint[i] * z_axis[i] for i in range(3))
    x_axis = [up_hint[i] - dot * z_axis[i] for i in range(3)]
   
    x_len = math.sqrt(sum(v * v for v in x_axis))
    x_axis = [v / x_len for v in x_axis]
   
    y_axis = [
        z_axis[1] * x_axis[2] - z_axis[2] * x_axis[1],
        z_axis[2] * x_axis[0] - z_axis[0] * x_axis[2],
        z_axis[0] * x_axis[1] - z_axis[1] * x_axis[0]
    ]
   
    R = [[x_axis[0], y_axis[0], z_axis[0]],
         [x_axis[1], y_axis[1], z_axis[1]],
         [x_axis[2], y_axis[2], z_axis[2]]]
   
    pitch = math.asin(-R[2][0])
    yaw = math.atan2(R[1][0], R[0][0])
    roll = math.atan2(R[2][1], R[2][2])
   
    roll = (roll + math.pi) % (2 * math.pi) - math.pi
    if abs(roll) > math.pi - 0.01:
        roll = 0.0
   
    alpha, beta, gamma = yaw_pitch_roll_to_alpha_beta_gamma(yaw, pitch, roll)
    return [alpha, beta, gamma]

def compute_approach_point(obj_pos, obj_ori, local_normal, half_size, offset_dist):
    offset_local = [local_normal[i] * (half_size + offset_dist) for i in range(3)]
    
    yaw, pitch, roll = alpha_beta_gamma_to_yaw_pitch_roll(obj_ori[0], obj_ori[1], obj_ori[2])
    normal_world = rotate_vector_by_euler(local_normal, yaw, pitch, roll)
    offset_world = rotate_vector_by_euler(offset_local, yaw, pitch, roll)
    
    approach_pos = [obj_pos[i] + offset_world[i] for i in range(3)]
    return approach_pos, normal_world

def move_to_target(target_handle, target_pos, target_ori, speed=0.008):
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

def sysCall_init():
    global cube, target, dest, vacuumSignalName
    
    sim = require('sim')
    
    cube_path = "/Dummy/Cuboid"
    dest_path = "/Dummy/BoxDst[0]"
    target_path = "/IRB140/link1_visible/manipulationSphereBase/manipulationSphere"
    vacuumSignalName = "BaxterVacuumCupWhithGUI__56___active"
    
    cube = sim.getObject(cube_path)
    target = sim.getObject(target_path)
    
    dest = {}
    dest['box']  = sim.getObject(dest_path)
    dest['wall0'] = sim.getObject(dest_path + '/wall[0]')
    dest['wall1'] = sim.getObject(dest_path + '/wall[1]')
    dest['wall2'] = sim.getObject(dest_path + '/wall[2]')
    dest['wall3'] = sim.getObject(dest_path + '/wall[3]')

def sysCall_thread():
    global vacuumSignalName
    
    sim = require('sim')

    cube_pos = sim.getObjectPosition(cube, -1)
    cube_ori = sim.getObjectOrientation(cube, -1)
    
    grab_normal_local = NORMALS[GRAB_SIDE]
    approach_pos, normal_world = compute_approach_point(
        cube_pos, cube_ori, grab_normal_local, cube_half_size, vacuumdist)
    
    tool_dir = [-normal_world[i] for i in range(3)]
    approach_ori = get_orientation_z_looking_at_normal(tool_dir)
    
    move_to_target(target, approach_pos, approach_ori)
    
    sim.setInt32Signal(vacuumSignalName, 1)
    sim.wait(1.5)
    
    retreat_pos = [approach_pos[i] + normal_world[i] * 0.3 for i in range(3)]
    move_to_target(target, retreat_pos, approach_ori)

    move_to_target(target, intermediate_pos, [0, 0, 0])
    sim.wait(1.5)

    wall0 = sim.getObjectPosition(dest['wall0'], -1)
    wall1 = sim.getObjectPosition(dest['wall1'], -1)
    wall2 = sim.getObjectPosition(dest['wall2'], -1)
    wall3 = sim.getObjectPosition(dest['wall3'], -1)
    
    dest_pos = [(a + b + c + d) / 4 for a, b, c, d in zip(wall0, wall1, wall2, wall3)]
    dest_ori = sim.getObjectOrientation(dest['box'], -1)
    
    
    release_normal_local = NORMALS[RELEASE_SIDE]
    release_approach_pos, release_normal_world = compute_approach_point(
        dest_pos, dest_ori, release_normal_local, box_half_height, vacuumdist)
    
    release_tool_dir = [-release_normal_world[i] for i in range(3)]
    release_approach_ori = get_orientation_z_looking_at_normal(release_tool_dir)
    
    
    insert_pos = [release_approach_pos[i] + release_normal_world[i] * 0.3 for i in range(3)]
    move_to_target(target, insert_pos, release_approach_ori)
    
    
    move_to_target(target, release_approach_pos, release_approach_ori)
    
    
    sim.setInt32Signal(vacuumSignalName, 0)
    sim.wait(1.0)
    
    final_retreat_pos = [release_approach_pos[i] + release_normal_world[i] * 0.5 for i in range(3)]
    move_to_target(target, final_retreat_pos, release_approach_ori)
    