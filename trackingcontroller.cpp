#include "trackingcontroller.h"
#include "onnxdetector.h"
#include "onnxsottracker.h"
#include <QDebug>
#include <QtMath>
#include <QFile>
#include <QCoreApplication>
#include <QDir>
#include <QFileInfo>

TrackingController::TrackingController(QObject *parent)
    : QObject(parent)
    , m_tracker(nullptr)
    , m_trackerThread(nullptr)
    , m_state(Idle)
    , m_frameWidth(1920)
    , m_frameHeight(1080)
    , m_deadZonePixels(0)
    , m_maxSpeed(0)
    , m_kp(0.0f)
    , m_ki(0.0f)
    , m_kd(0.0f)
    , m_k_ff(0.0f)
    , m_T_predict(0)
    , m_integralX(0.0f)
    , m_integralY(0.0f)
    , m_prevErrorX(0.0f)
    , m_prevErrorY(0.0f)
    , m_I_max(15.0f)
    , m_pidInitialized(false)
{
    const QStringList candidatePaths = {
        "models/yolov8n.onnx",
        QCoreApplication::applicationDirPath() + "/models/yolov8n.onnx",
        QCoreApplication::applicationDirPath() + "/../models/yolov8n.onnx",
        QCoreApplication::applicationDirPath() + "/../../models/yolov8n.onnx",
        QCoreApplication::applicationDirPath() + "/../../../models/yolov8n.onnx",
        QDir::currentPath() + "/models/yolov8n.onnx",
        QDir::currentPath() + "/../models/yolov8n.onnx",
        QDir::currentPath() + "/../../models/yolov8n.onnx",
        QDir::currentPath() + "/../../../models/yolov8n.onnx"
    };
    QString foundPath;
    for (const auto& path : candidatePaths) {
        if (QFile::exists(path)) {
            foundPath = path;
            break;
        }
    }
    if (!foundPath.isEmpty()) {
        auto detector = std::make_shared<OnnxDetector>();
        DetectorConfig cfg;
        cfg.useGpu = true;
        if (detector->loadModel(foundPath, cfg)) {
            m_detector = detector;
            qDebug() << "[TrackingController] DirectML AI 目标检测引擎加载成功:" << foundPath;
        }
    }
}

TrackingController::~TrackingController()
{
    stopTracking();
}

void TrackingController::startSelection()
{
    if (m_state == Tracking || m_state == Selecting || m_state == Initializing) {
        stopTracking();
    }
    m_state = Selecting;
    emit stateChanged(m_state);
    emit statusMessage("请在视频画面上框选要跟踪的目标");
}

void TrackingController::setTarget(const QImage& frame, const QRectF& targetRect)
{
    qDebug() << "[TrackCtrl] setTarget begin, state=" << m_state
             << " frame=" << frame.width() << "x" << frame.height()
             << " target=" << targetRect;

    if (m_state != Selecting) {
        qWarning() << "[TrackingController] 不在框选状态，无法设置目标";
        return;
    }

    // 清理旧的跟踪器（先停线程，再删对象，避免跨线程访问）
    if (m_tracker) {
        QObject::disconnect(m_tracker, nullptr, nullptr, nullptr);
    }
    if (m_trackerThread) {
        m_trackerThread->quit();
        m_trackerThread->wait();
    }
    delete m_tracker;
    m_tracker = nullptr;
    delete m_trackerThread;
    m_trackerThread = nullptr;
    qDebug() << "[TrackCtrl] 旧 tracker 清理完毕";

    // 自动开启本次跟踪的飞行黑匣子记录
    startFlightRecord();

    // C9：创建 tracker + 线程后投递异步初始化（init 含核响应运算，移出 UI 线程）
    m_trackerThread = new QThread(this);
    m_tracker = new ObjectTracker(nullptr);
    m_tracker->setTrackingKernel(m_kernel);
    if (m_kernel == TrackingKernel::KERNEL_LIGHTTRACK) {
        const QString prefix = m_sotModelPrefix.isEmpty() ? QStringLiteral("lighttrack") : m_sotModelPrefix;
        if (!m_sotEngine || m_loadedSotModelPrefix != prefix) {
            SotTrackerConfig cfg;
            cfg.modelId          = prefix;
            cfg.templateModel    = resolveModelPath(prefix + QStringLiteral("_template.onnx"));
            cfg.searchModelSmall = resolveModelPath(prefix + QStringLiteral("_search_256.onnx"));
            cfg.searchModelBig   = resolveModelPath(prefix + QStringLiteral("_search_288.onnx"));
            cfg.useGpu = true;
            m_sotEngine = std::make_shared<OnnxSotTracker>(cfg);
            m_loadedSotModelPrefix = prefix;
        }
        m_tracker->setSotEngine(m_sotEngine);
    }
    m_tracker->setRedetectionEnabled(m_redetectionEnabled);
    if (m_detector) {
        m_tracker->setDetector(m_detector);
    }

    connect(m_tracker, &ObjectTracker::initDone, this, &TrackingController::onTrackerInitDone);
    connect(m_tracker, &ObjectTracker::trackingDone, this, [this](const TrackResult& result) {
        m_isProcessingFrame.store(false);  // R-02: 帧处理完成，允许下一帧进入
        m_lastResult = result;
        emit trackingResult(result);
        emit drawTrackingBox(result.bbox, result.occluded);

        if (result.valid && !result.occluded) {
            computePTZControl(result);
        } else {
            emit ptzControlDelta(0, 0, 0, 0);
            recordFlightFrame(result, 0, 0, 0, 0);
        }
    });
    connect(m_tracker, &ObjectTracker::trackingLost, this, &TrackingController::onTrackingLost);
    connect(m_tracker, &ObjectTracker::trackingRecovered, this, &TrackingController::onTrackingRecovered);

    m_tracker->moveToThread(m_trackerThread);
    // Step6：跟踪为计算密集型，降低调度优先级，避免挤占 UI/取流线程
    m_trackerThread->setPriority(QThread::LowPriority);
    m_trackerThread->start();

    QMetaObject::invokeMethod(m_tracker, "initSlot",
                              Qt::QueuedConnection,
                              Q_ARG(QImage, frame), Q_ARG(QRectF, targetRect));

    // 状态先置 Initializing：初始化完成前 processFrame 自动丢帧
    m_state = Initializing;
    m_lastResult = TrackResult();
    resetPidState();

    emit stateChanged(m_state);
    emit statusMessage("跟踪器初始化中...");
    emit drawTrackingBox(targetRect, false);
    qDebug() << "[TrackCtrl] setTarget done, state=Initializing（异步 init 已投递）";
}

// C9：异步初始化回调（worker 线程 emit，队列到主线程）
void TrackingController::onTrackerInitDone(bool ok, const QString& modelInfo)
{
    // 初始化期间用户可能已取消框选/重新框选，仅在 Initializing 态下生效
    if (m_state != Initializing) {
        return;
    }

    if (!ok) {
        qWarning() << "[TrackCtrl] tracker 异步 init 失败";
        stopTracking();
        emit statusMessage("跟踪器初始化失败，请重新框选");
        return;
    }

    qDebug() << "[TrackCtrl] tracker 异步 init 成功，model=" << modelInfo;
    m_state = Tracking;
    emit stateChanged(m_state);
    emit statusMessage("目标跟踪已启动");
}

void TrackingController::processFrame(const QImage& frame)
{
    if ((m_state != Tracking && m_state != Lost) || !m_tracker) {
        return;
    }

    // 修复P2#13: 空帧防护，避免传递无效帧给跟踪器
    if (frame.isNull()) {
        return;
    }

    // 更新画面尺寸（如果变化）
    if (frame.width() != m_frameWidth || frame.height() != m_frameHeight) {
        m_frameWidth = frame.width();
        m_frameHeight = frame.height();
    }

    // R-02: 背压控制——如果上一帧还在处理中，丢弃当前帧
    if (m_isProcessingFrame.exchange(true)) {
        return;  // 丢弃，保证队列最多1帧
    }

    // 跨线程异步调用：帧数据发送到 worker 线程处理
    QMetaObject::invokeMethod(m_tracker, "processFrameSlot",
                              Qt::QueuedConnection,
                              Q_ARG(QImage, frame));
}

// 重置PID积分（框选新目标或状态切换时调用）
void TrackingController::resetPidState()
{
    m_integralX = 0.0f;
    m_integralY = 0.0f;
    m_prevErrorX = 0.0f;
    m_prevErrorY = 0.0f;
    m_pidInitialized = false;
    m_isProcessingFrame.store(false);  // R-02: PID重置时一并重置
}

// ==============================
// PTZ速度控制
//     策略：KF预测前馈 + PID反馈
//
//  前馈通道（Feedforward）：
//      利用KF估计的目标运动速度，提前映射为PTZ补偿速度
//      feedforwardX = K_ff × vx
//      目的：消除匀速跟踪时的稳态脱靶量
//
//  预测模块（Prediction）：
//      将KF平滑位置向前预测 T_predict 帧
//      predictX = kfX + vx × T_predict
//      目的：补偿通信延迟和云台机械响应延迟
//
//  PID反馈通道：
//      error = 未来预测位置 - 画面中心
//      P = Kp × error
//      I = clamp(I + Ki × error, -Imax, Imax)  — 积分消除系统偏差
//      D = Kd × (error - prevError)            — 微分抑制振荡
//      PID_out = P + I + D
//
//  混合输出：
//      speed = feedforward + PID_out
//      speed = clamp(speed, -maxSpeed, maxSpeed)
//      死区过滤
// ==============================
void TrackingController::computePTZControl(const TrackResult& result)
{
    const float centerX = m_frameWidth / 2.0f;
    const float centerY = m_frameHeight / 2.0f;

    // === 1. 提取KF状态 ===
    const float kfX = result.kfX;    // KF滤波后的平滑位置
    const float kfY = result.kfY;
    const float kfVx = result.kfVx;  // KF估计的目标运动速度
    const float kfVy = result.kfVy;

    // === 2. 预测前馈：预测未来 T_predict 帧后的目标位置 ===
    const float predictX = kfX + kfVx * m_T_predict;
    const float predictY = kfY + kfVy * m_T_predict;

    // 预测脱靶量（正值=目标在中心右侧/下方，云台需向右/下转）
    const float errorX = predictX - centerX;
    const float errorY = predictY - centerY;

    // 死区：误差太小不产生动作
    const float errorXEffective = (std::abs(errorX) < m_deadZonePixels) ? 0.0f : errorX;
    const float errorYEffective = (std::abs(errorY) < m_deadZonePixels) ? 0.0f : errorY;

    // 单轴独立死区判断：只清零在死区内的轴的积分，避免另一轴积分残留导致微动
    if (errorXEffective == 0.0f) {
        m_integralX = 0.0f;
    }
    if (errorYEffective == 0.0f) {
        m_integralY = 0.0f;
    }

    // 两轴都在死区 → 直接返回，同时更新上一帧误差避免 D 项跳变
    if (errorXEffective == 0.0f && errorYEffective == 0.0f) {
        m_prevErrorX = errorX;
        m_prevErrorY = errorY;
        emit ptzControlDelta(0, 0, 0, 0);
        recordFlightFrame(result, 0, 0, qRound(errorX), qRound(errorY));
        return;
    }

    // === 3. 速度前馈：目标运动速度直接映射为PTZ补偿速度 ===
    const float vFeedX = m_k_ff * kfVx;
    const float vFeedY = m_k_ff * kfVy;

    // === 4. PID反馈控制 ===

    // 4a. P项 — 比例响应脱靶量
    const float pX = m_kp * errorXEffective;
    const float pY = m_kp * errorYEffective;

    // 4b. I项 — 积分消除稳态误差（带防饱和clamp）
    // dt = 1 帧（跟踪器每帧一次输出）
    m_integralX += m_ki * errorXEffective;
    m_integralY += m_ki * errorYEffective;
    m_integralX = qBound(-m_I_max, m_integralX, m_I_max);
    m_integralY = qBound(-m_I_max, m_integralY, m_I_max);

    // 4c. D项 — 微分抑制振荡（首次跳过，使用上一帧误差计算变化率）
    // 使用原始 error 而非 errorXEffective，避免死区边界来回跳动时 D 项产生尖峰
    float dX = 0.0f;
    float dY = 0.0f;
    if (m_pidInitialized) {
        dX = m_kd * (errorX - m_prevErrorX);
        dY = m_kd * (errorY - m_prevErrorY);
    } else {
        m_pidInitialized = true;
    }

    m_prevErrorX = errorX;
    m_prevErrorY = errorY;

    // PID总输出
    const float pidX = pX + m_integralX + dX;
    const float pidY = pY + m_integralY + dY;

    // === 5. 前馈 + 反馈混合 ===
    float speedXf = vFeedX + pidX;
    float speedYf = vFeedY + pidY;

    // === 6. 安全限幅 ===
    speedXf = qBound(-static_cast<float>(m_maxSpeed), speedXf, static_cast<float>(m_maxSpeed));
    speedYf = qBound(-static_cast<float>(m_maxSpeed), speedYf, static_cast<float>(m_maxSpeed));

    // === 7. 输出 ===
    // R-03: speedX/speedY 保留正负号，由 MainWindow 根据符号决定方向
    const int outDeltaX = qRound(errorXEffective);
    const int outDeltaY = qRound(errorYEffective);
    const int outSpeedX = qRound(speedXf);
    const int outSpeedY = qRound(speedYf);

    emit ptzControlDelta(outDeltaX, outDeltaY, outSpeedX, outSpeedY);
    recordFlightFrame(result, outSpeedX, outSpeedY, outDeltaX, outDeltaY);
}

void TrackingController::stopTracking()
{
    // 修复P0#2: 严格顺序: disconnect → quit → wait → delete tracker → delete thread
    if (m_tracker) {
        disconnect(m_tracker, nullptr, nullptr, nullptr);  // 断开所有信号
    }
    if (m_trackerThread) {
        m_trackerThread->quit();
        m_trackerThread->wait();
    }
    if (m_tracker) {
        delete m_tracker;
        m_tracker = nullptr;
    }
    if (m_trackerThread) {
        delete m_trackerThread;
        m_trackerThread = nullptr;
    }
    stopFlightRecord();
    m_isProcessingFrame.store(false);  // R-02: 停止跟踪时重置
    m_state = Idle;
    emit stateChanged(m_state);
    emit statusMessage("跟踪已停止");
    emit drawTrackingBox(QRectF(), false);
}

void TrackingController::pauseTracking()
{
    if (m_state == Tracking) {
        m_state = Paused;
        emit stateChanged(m_state);
        emit statusMessage("跟踪已暂停");
    }
}


void TrackingController::triggerScaleCalibration()
{
    if (m_tracker) {
        QMetaObject::invokeMethod(m_tracker, "triggerScaleCalibration", Qt::QueuedConnection);
    }
}

void TrackingController::resumeTracking()
{
    if (m_state == Paused) {
        m_state = Tracking;
        emit stateChanged(m_state);
        emit statusMessage("跟踪已恢复");
    }
}

void TrackingController::onTrackingLost()
{
    if (m_state == Tracking) {
        m_state = Lost;
        resetPidState(); // 目标丢失时清空积分，防止脱靶期间积分饱和
        emit stateChanged(m_state);
        emit statusMessage("目标丢失，尝试恢复中...");
    }
}

void TrackingController::onTrackingRecovered()
{
    if (m_state == Lost) {
        m_state = Tracking;
        resetPidState(); // 伺服平稳软启动：重置 PID 积分与微分历史，避免大跳变导致云台甩头
        emit stateChanged(m_state);
        emit statusMessage("目标已恢复");
    }
}

void TrackingController::setTrackingKernel(TrackingKernel k)
{
    if (m_kernel == k) return;
    m_kernel = k;
    if (m_state == Tracking || m_state == Initializing) {
        emit statusMessage("新跟踪内核将在下次框选时生效");
    }
}

void TrackingController::setSotModelPrefix(const QString& prefix)
{
    const QString normalized = prefix.trimmed().isEmpty() ? QStringLiteral("lighttrack") : prefix.trimmed();
    if (m_sotModelPrefix == normalized) return;
    m_sotModelPrefix = normalized;
    if ((m_state == Tracking || m_state == Initializing) && m_kernel == TrackingKernel::KERNEL_LIGHTTRACK) {
        emit statusMessage("新跟踪模型将在下次框选时生效");
    }
}

QString TrackingController::resolveModelPath(const QString& modelName) const
{
    QString cleanName = modelName.trimmed();
    if (cleanName.contains(" ")) {
        cleanName = cleanName.split(" ").first();
    }
    const QStringList candidates = {
        cleanName,
        "models/" + cleanName,
        QCoreApplication::applicationDirPath() + "/models/" + cleanName,
        QCoreApplication::applicationDirPath() + "/../models/" + cleanName,
        QCoreApplication::applicationDirPath() + "/../../models/" + cleanName,
        QCoreApplication::applicationDirPath() + "/../../../models/" + cleanName,
        QDir::currentPath() + "/models/" + cleanName,
        QDir::currentPath() + "/../models/" + cleanName,
        QDir::currentPath() + "/../../models/" + cleanName,
        QDir::currentPath() + "/../../../models/" + cleanName
    };
    for (const auto &path : candidates) {
        if (QFile::exists(path)) {
            return path;
        }
    }
    return cleanName;
}

void TrackingController::setRedetectionEnabled(bool enabled)
{
    m_redetectionEnabled = enabled;
    if (m_tracker) {
        m_tracker->setRedetectionEnabled(enabled);
    }
}

void TrackingController::startFlightRecord()
{
    stopFlightRecord();

    QDir dir(QStringLiteral("日志"));
    if (!dir.exists()) {
        dir.mkpath(".");
    }

    const QString timeStr = QDateTime::currentDateTime().toString("yyyyMMdd_HHmmss");
    m_flightFilePath = dir.filePath(QString("track_%1.csv").arg(timeStr));
    m_flightFile.setFileName(m_flightFilePath);

    if (m_flightFile.open(QIODevice::WriteOnly | QIODevice::Text)) {
        m_flightStream.setDevice(&m_flightFile);
        m_flightStream << "timestamp,frame,mode,state,x,y,w,h,kf_x,kf_y,kf_vx,kf_vy,err_x,err_y,speed_x,speed_y,psr,amft_r,amft_tau,occluded,recovered,fps,proc_ms,kernel\n";
        m_flightStream.flush();
        m_flightFrameCounter = 0;
        qInfo() << "[FlightRecorder] 跟踪飞行数据自动记录开启:" << m_flightFilePath;
        emit statusMessage(QString("飞行数据记录已启动: %1").arg(QFileInfo(m_flightFilePath).fileName()));
    } else {
        qWarning() << "[FlightRecorder] 无法创建飞行数据文件:" << m_flightFilePath;
    }
}

void TrackingController::recordFlightFrame(const TrackResult& result, int speedX, int speedY, int deltaX, int deltaY)
{
    if (!m_flightFile.isOpen()) return;

    ++m_flightFrameCounter;
    const QString timestamp = QDateTime::currentDateTime().toString("HH:mm:ss.zzz");
    const QString modeStr = m_redetectionEnabled ? "MOT_AI" : "SOT_PURE";
    const int stateInt = static_cast<int>(result.state);

    m_flightStream << timestamp << ","
                   << m_flightFrameCounter << ","
                   << modeStr << ","
                   << stateInt << ","
                   << QString::number(result.bbox.x(), 'f', 2) << ","
                   << QString::number(result.bbox.y(), 'f', 2) << ","
                   << QString::number(result.bbox.width(), 'f', 2) << ","
                   << QString::number(result.bbox.height(), 'f', 2) << ","
                   << QString::number(result.kfX, 'f', 2) << ","
                   << QString::number(result.kfY, 'f', 2) << ","
                   << QString::number(result.kfVx, 'f', 2) << ","
                   << QString::number(result.kfVy, 'f', 2) << ","
                   << deltaX << ","
                   << deltaY << ","
                   << speedX << ","
                   << speedY << ","
                   << QString::number(result.psr, 'f', 2) << ","
                   << QString::number(result.amftScore, 'f', 4) << ","
                   << QString::number(result.amftTau, 'f', 4) << ","
                   << (result.occluded ? 1 : 0) << ","
                   << (result.recovered ? 1 : 0) << ","
                   << QString::number(result.fps, 'f', 1) << ","
                   << QString::number(result.procMs, 'f', 2) << ","
                   << (m_kernel == TrackingKernel::KERNEL_LIGHTTRACK ? m_sotModelPrefix : QStringLiteral("DSST")) << "\n";

    if (m_flightFrameCounter % 15 == 0) {
        m_flightStream.flush();
    }
}

void TrackingController::stopFlightRecord()
{
    if (m_flightFile.isOpen()) {
        m_flightStream.flush();
        m_flightFile.close();
        if (m_flightFrameCounter > 0) {
            qInfo() << "[FlightRecorder] 跟踪飞行数据已保存:" << m_flightFilePath
                    << "共" << m_flightFrameCounter << "帧";
            emit statusMessage(QString("飞行数据已保存至 日志/%1 (共%2帧)")
                               .arg(QFileInfo(m_flightFilePath).fileName())
                               .arg(m_flightFrameCounter));
        }
    }
    m_flightFrameCounter = 0;
}
