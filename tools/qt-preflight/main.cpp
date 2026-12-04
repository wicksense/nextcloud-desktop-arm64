// SPDX-License-Identifier: GPL-2.0-or-later
// Compile/link only: catch required public Qt API omissions before building QML
// or fetching application source. This executable is not run or packaged.
#include <QGuiApplication>
#include <QOpenGLContext>
#include <QtOpenGL/QOpenGLFunctions_2_0>

static_assert(QT_CONFIG(sessionmanager), "Nextcloud requires session management");
static_assert(QT_CONFIG(opengl), "Preserve the standard Qt OpenGL backend");

int main(int argc, char **argv)
{
    QGuiApplication app(argc, argv);
    QOpenGLContext context;
    QOpenGLFunctions_2_0 functions;
    return app.isSessionRestored() ? 1 : 0;
}
