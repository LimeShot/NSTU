import math

def vector_to_euler_y_up(direction):
    x, y, z = direction
    
    yaw = math.atan2(x, z)
    
    pitch = math.asin(max(-1.0, min(1.0, y)))
    
    roll = 0.0 
    
    return [yaw, pitch, roll]
    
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
   
    alpha, beta, gamma = sim.yawPitchRollToAlphaBetaGamma(yaw, pitch, roll)
    return [alpha, beta, gamma]

def sysCall_init():    
    sim = require('sim')
    
    marks_path = "/Dummy/Cuboid"
    target_path = "/IRB140/link1_visible/manipulationSphereBase/manipulationSphere"
    paintSignalName = "BaxterVacuumCupWhithGUI__56___active"
    
    self.marks = {}
    for i in range(2):
       self.marks[i] =  sim.getObject(marks_path+f"[{i}]")
    self.target = sim.getObject(target_path)


def sysCall_thread():
    
    sim = require('sim')
    
    startPointPos  = sim.getObjectPosition(self.marks[0], -1)
    finishPointPos = sim.getObjectPosition(self.marks[1], -1)
    
    dX = finishPointPos[0] - startPointPos[0]
    dY = finishPointPos[1] - startPointPos[1]
    N = 10
    stepX = dX/N
    stepY = dY/N
    
    startTargetPos = startPointPos.copy()
    startTargetPos[2] += 0.2
    
    sim.setObjectPosition(self.target, -1, startTargetPos)
    
    for stepRow in range (0, N+1):
        if (stepRow>0):
            currPos = sim.getObjectPosition(self.target, -1)
            currPos[1] += stepY
            sim.setObjectPosition(self.target, -1, currPos) 
            sim.wait(0.01)
            
        for stepCol in range (0, N):
            currPos = sim.getObjectPosition(self.target, -1) 
            sim.wait(0.01)
            if stepRow%2 == 0:
                currPos[0] += stepX
            else: 
                currPos[0] -= stepX
            sim.setObjectPosition(self.target, -1, currPos) 
            sim.wait(0.01)
            
    O = [(startPointPos[i] + finishPointPos[i]) / 2 for i in range(3)]
            
    Ox = O[0]
    Oy = O[1]

    R = math.hypot(finishPointPos[0] + 0.2 - startPointPos[0] - 0.2, finishPointPos[1] - 0.2 - startPointPos[1] + 0.2) / 2

    steps = 20
    delta = 2*math.pi/steps
    
    for i in range(steps + 1):
        t = i * delta
        angle = 0 + t
        Px = Ox + R * math.cos(angle)
        Py = Oy + R * math.sin(angle)
        
        target_pos = [Px,Py, 0.07]
        
        vector_to_center = [O[i] - target_pos[i] for i in range(3)]
        vector_norm = math.sqrt(sum([vector_to_center[i]**2 for i in range(3)]))
        
        vector_to_center = [vector_to_center[i]/vector_norm for i in range(3)]
        
        goida = get_orientation_z_looking_at_normal(vector_to_center)
        
        sim.setObjectPosition(self.target, target_pos, -1)
        sim.setObjectOrientation(self.target, goida, -1)
        sim.wait(1)
        
    