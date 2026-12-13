#include <QGuiApplication>
#include <QQuickView>
#include <QQuickItem>
#include <QQmlContext>
#include <QQmlError>
#include <QQuickWindow>
#include <QSurfaceFormat>
#include <QScreen>
#include <QProcess>
#include <QTimer>
#include <QStandardPaths>
#include <QDebug>
#include <LayerShellQt/Shell>
#include <LayerShellQt/Window>

class MediaController final : public QObject {
    Q_OBJECT
    Q_PROPERTY(QString title READ title NOTIFY changed)
    Q_PROPERTY(QString artist READ artist NOTIFY changed)
    Q_PROPERTY(QString player READ player NOTIFY changed)
    Q_PROPERTY(bool playing READ playing NOTIFY changed)
    Q_PROPERTY(bool available READ available NOTIFY changed)
public:
    explicit MediaController(QObject *parent = nullptr) : QObject(parent) {
        m_executable = QStandardPaths::findExecutable(QStringLiteral("playerctl"));
        connect(&m_query, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
            const QString output = QString::fromUtf8(m_query.readAllStandardOutput());
            if (status != QProcess::NormalExit || code != 0) { setState({}); return; }
            QStringList selected;
            for (const QString &line : output.split('\n', Qt::SkipEmptyParts)) {
                const QStringList fields = line.split('\t');
                if (fields.size() < 4 || fields[2].isEmpty()) continue;
                if (selected.isEmpty()) selected = fields;
                if (fields[0] == QStringLiteral("Playing")) { selected = fields; break; }
            }
            setState(selected);
        });
        connect(&m_query, &QProcess::errorOccurred, this, [this](QProcess::ProcessError) { setState({}); });
        m_query.setStandardErrorFile(QProcess::nullDevice());
        m_timer.setInterval(1250);
        connect(&m_timer, &QTimer::timeout, this, &MediaController::refresh);
        if (!m_executable.isEmpty()) { m_timer.start(); refresh(); }
    }
    QString title() const { return m_title; }
    QString artist() const { return m_artist; }
    QString player() const { return m_player; }
    bool playing() const { return m_playing; }
    bool available() const { return !m_title.isEmpty(); }
    Q_INVOKABLE void toggle() { command(QStringLiteral("play-pause")); }
    Q_INVOKABLE void previous() { command(QStringLiteral("previous")); }
    Q_INVOKABLE void next() { command(QStringLiteral("next")); }
signals:
    void changed();
private:
    void refresh() {
        if (m_query.state() != QProcess::NotRunning || m_executable.isEmpty()) return;
        m_query.start(m_executable, {QStringLiteral("--all-players"), QStringLiteral("metadata"),
            QStringLiteral("--format"), QStringLiteral("{{status}}\t{{playerName}}\t{{title}}\t{{artist}}")});
    }
    void command(const QString &action) {
        if (m_executable.isEmpty() || !available()) return;
        QStringList args;
        if (!m_player.isEmpty()) args << QStringLiteral("--player") << m_player;
        args << action;
        auto *process = new QProcess(this);
        process->setStandardOutputFile(QProcess::nullDevice());
        process->setStandardErrorFile(QProcess::nullDevice());
        connect(process, &QProcess::finished, this, [this, process](int, QProcess::ExitStatus) {
            process->deleteLater(); refresh();
        });
        connect(process, &QProcess::errorOccurred, process, &QObject::deleteLater);
        process->start(m_executable, args);
    }
    void setState(const QStringList &fields) {
        const bool active = fields.size() >= 4;
        const QString title = active ? fields[2] : QString();
        const QString artist = active ? fields[3] : QString();
        const QString player = active ? fields[1] : QString();
        const bool playing = active && fields[0] == QStringLiteral("Playing");
        if (m_title == title && m_artist == artist && m_player == player && m_playing == playing) return;
        m_title = title; m_artist = artist; m_player = player; m_playing = playing;
        emit changed();
    }
    QString m_executable, m_title, m_artist, m_player;
    bool m_playing = false;
    QProcess m_query;
    QTimer m_timer;
};

int main(int argc, char *argv[]) {
    if (qEnvironmentVariable("XDG_SESSION_TYPE") != QStringLiteral("wayland")) {
        qCritical() << "This prototype requires a native Wayland session.";
        return 1;
    }
    qputenv("QT_QPA_PLATFORM", "wayland");
    LayerShellQt::Shell::useLayerShell();
    QGuiApplication app(argc, argv);
    app.setApplicationName(QStringLiteral("boring-notch-linux"));
    app.setApplicationDisplayName(QStringLiteral("Boring Notch Linux"));
    QQuickWindow::setDefaultAlphaBuffer(true);
    MediaController media;
    QQuickView view;
    view.setTitle(QStringLiteral("Boring Notch Linux"));
    view.setFlags(Qt::FramelessWindowHint | Qt::WindowDoesNotAcceptFocus);
    QSurfaceFormat format = view.format();
    format.setAlphaBufferSize(8);
    view.setFormat(format);
    view.setColor(Qt::transparent);
    view.setScreen(app.primaryScreen());
    view.setResizeMode(QQuickView::SizeViewToRootObject);
    auto *layer = LayerShellQt::Window::get(&view);
    layer->setScope(QStringLiteral("boring-notch-linux"));
    layer->setAnchors(LayerShellQt::Window::AnchorTop);
    layer->setLayer(LayerShellQt::Window::LayerTop);
    layer->setExclusiveZone(0);
    layer->setKeyboardInteractivity(LayerShellQt::Window::KeyboardInteractivityNone);
    layer->setDesiredSize(QSize(236, 36));
    view.rootContext()->setContextProperty(QStringLiteral("media"), &media);
    view.setSource(QUrl(QStringLiteral("qrc:/Main.qml")));
    if (view.status() == QQuickView::Error || !view.rootObject()) {
        for (const QQmlError &error : view.errors()) qCritical() << error.toString();
        return 2;
    }
    auto *root = view.rootObject();
    auto sync = [&view, layer, root]() {
        const QSize size(qRound(root->width()), qRound(root->height()));
        layer->setDesiredSize(size);
        view.resize(size);
    };
    QObject::connect(root, &QQuickItem::widthChanged, &view, sync);
    QObject::connect(root, &QQuickItem::heightChanged, &view, sync);
    sync();
    view.show();
    return app.exec();
}
#include "main.moc"
