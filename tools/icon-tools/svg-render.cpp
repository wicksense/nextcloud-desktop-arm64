// SPDX-License-Identifier: GPL-2.0-or-later
#include <QGuiApplication>
#include <QImage>
#include <QPainter>
#include <QSvgRenderer>
#include <QStringList>

// Implements the width/height/input/output CLI used by upstream GenerateIconsUtils.
int main(int argc, char **argv)
{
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
