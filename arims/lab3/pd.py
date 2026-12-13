def sysCall_init():
    sim = require('sim')

def setWheelSpeedForDir(direction, speed_RadPerSec):
    if direction > 100: direction = 100
    if direction < -100: direction = -100
    
    alpha, beta, gamma = sim.getObjectOrientation(steeringWheelBaseID, sim.handle_parent)
    gamma = direction * 0.0236
    
    sim.setObjectOrientation(steeringWheelBaseID, sim.handle_parent, [alpha, beta, gamma])

    kLeft, kRight, b = 0.02, -0.02, 1.0
    if direction >= 0:
        powerL = 1.0
        powerR = direction * kRight + b
    else:
        powerL = direction * kLeft + b
        powerR = 1.0

    leftSpeed  = speed_RadPerSec * powerL
    rightSpeed = speed_RadPerSec * powerR

    sim.setJointTargetVelocity(frontLeftID,  leftSpeed)
    sim.setJointTargetVelocity(frontRightID, rightSpeed)


def sysCall_thread():
    sim.setStepping(True)
    sim.handleVisionSensor(sim.handle_all)

    global frontLeftID, frontRightID, steeringWheelBaseID

    frontLeftID  = sim.getObject("/Husky2x4/front_left_wheel")
    frontRightID = sim.getObject("/Husky2x4/front_right_wheel")
    steeringWheelBaseID = sim.getObject("/Husky2x4/SteeringDial/SteeringWheelBase")

    L1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L1")
    L2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L2")
    L3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L3")
    L4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L4")
    R1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R1")
    R2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R2")
    R3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R3")
    R4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R4")

    baseSpeed = 4
    KP = 250
    KD = 18
    maxDir = 100
    INVERT_ERROR = True

    previous_error = 0
    previousTime = 0
    first_step = True

    while True:
        arrL1 = sim.readVisionSensor(L1)[1]
        arrL2 = sim.readVisionSensor(L2)[1]
        arrL3 = sim.readVisionSensor(L3)[1]
        arrL4 = sim.readVisionSensor(L4)[1]
        arrR1 = sim.readVisionSensor(R1)[1]
        arrR2 = sim.readVisionSensor(R2)[1]
        arrR3 = sim.readVisionSensor(R3)[1]
        arrR4 = sim.readVisionSensor(R4)[1]

        left_avg  = (arrL1[10] + arrL2[10] + arrL3[10] + arrL4[10]) / 4.0
        right_avg = (arrR1[10] + arrR2[10] + arrR3[10] + arrR4[10]) / 4.0

        error = right_avg - left_avg
        if INVERT_ERROR:
            error = -error

        currentTime = sim.getSimulationTime()
        deltaTime = currentTime - previousTime if previousTime > 0 else 0.05
        if deltaTime <= 0: deltaTime = 0.05

        if first_step:
            diffPart = 0
            first_step = False
        else:
            diffPart = ((error - previous_error) / deltaTime) * KD

        newDir = error * KP + diffPart
        if newDir > maxDir: newDir = maxDir
        if newDir < -maxDir: newDir = -maxDir

        setWheelSpeedForDir(newDir, baseSpeed)

        print("L={:.2f} R={:.2f} | err={:.3f} | dir={:.1f}".format(left_avg, right_avg, error, newDir))

        previous_error = error
        previousTime = currentTime
        sim.step()