// SPDX-License-Identifier: GPL-2.0-or-later
// Compile the actual upstream backend, without the application's QML dependency.
#include "gui/filedetails/datefieldbackend.h"
#include <QCoreApplication>
#include <QDateTime>
#include <QDebug>
#include <QTimeZone>

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    const QDate date(2026, 12, 1), minimum(2026, 11, 26), maximum(2026, 12, 6);
    const auto millis = [](const QDate &value) {
        return value.startOfDay(QTimeZone::utc()).toMSecsSinceEpoch();
    };
    OCC::Quick::DateFieldBackend backend;
    backend.setDateMsecs(millis(date));
    backend.setMinimumDateMsecs(millis(minimum));
    backend.setMaximumDateMsecs(millis(maximum));
    qInfo() << "zone" << QTimeZone::systemTimeZoneId()
            << "date/min/max" << backend.date() << backend.minimumDate() << backend.maximumDate();
    if (backend.date() != date || backend.minimumDate() != minimum || backend.maximumDate() != maximum
        || backend.dateMsecs() != millis(date) || backend.minimumDateMsecs() != millis(minimum)
        || backend.maximumDateMsecs() != millis(maximum) || !backend.validDate()) {
        qCritical() << "UTC date boundary round trip failed";
        return 42;
    }
    return 0;
}
