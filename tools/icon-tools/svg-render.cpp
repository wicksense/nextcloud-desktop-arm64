// SPDX-License-Identifier: GPL-2.0-or-later
#include <QGuiApplication>
#include <QImage>
#include <QPainter>
#include <QSvgRenderer>
#include <QStringList>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <thread>

// Qt can show a modal Windows error dialog when its platform plugin is absent.
// Keep this tool bounded even if initialization, SVG rendering or shutdown hangs.
class Deadline {
    std::mutex mutex;
    std::condition_variable changed;
    bool done = false;
    std::thread worker{[this] {
        std::unique_lock<std::mutex> lock(mutex);
        if (!changed.wait_for(lock, std::chrono::seconds(30), [this] { return done; })) {
            std::fputs("SVG renderer exceeded 30 seconds; inspect Qt plugin setup.\n", stderr);
            std::fflush(stderr);
            std::_Exit(124);
        }
    }};
public:
    ~Deadline() {
        { std::lock_guard<std::mutex> lock(mutex); done = true; }
        changed.notify_one();
        worker.join();
    }
};

// Implements the width/height/input/output CLI used by upstream GenerateIconsUtils.
int main(int argc, char **argv)
{
    Deadline deadline;
    QGuiApplication app(argc, argv);
    const auto a = app.arguments();
    if (a.size() != 8 || a[1] != "-w" || a[3] != "-h" || a[6] != "-o") return 2;
    const int w = a[2].toInt(), h = a[4].toInt();
    if (w < 1 || h < 1 || w > 4096 || h > 4096) return 2;
    QSvgRenderer svg(a[5]);
    if (!svg.isValid()) return 3;
    QImage image(w, h, QImage::Format_ARGB32_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    svg.render(&painter);
    painter.end();
    return image.save(a[7], "PNG") ? 0 : 4;
}
