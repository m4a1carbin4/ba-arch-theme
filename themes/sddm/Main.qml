import QtQuick
import QtQuick.Effects
import "settings.js" as S

Rectangle {
    id: root
    width: 1920; height: 1080
    color: "#1b2140"
    readonly property real s: Math.min(width / 1920, height / 1080)
    readonly property string ff: config.font || "Noto Sans CJK KR"
    readonly property color pink: S.cfg.accent
    readonly property color mint: S.cfg.accent2
    readonly property color ink: "#2b3a5c"
    property bool login: false
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property int userIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
    property string userName: ""
    property string userLabel: ""
    property string userIcon: ""
    property string status: ""
    property bool busy: false
    Timer { interval: 15000; running: root.busy; onTriggered: root.busy = false }

    function pickUser() {
        var it = users.itemAt(userIndex)
        if (it) { userName = it.n; userLabel = it.r !== "" ? it.r : it.n; userIcon = it.ic }
    }
    function open() { if (!login) { login = true; pw.forceActiveFocus() } }
    function submit() {
        if (busy) return
        busy = true; status = ""
        sddm.login(userName, pw.text, sessionIndex)
    }

    Repeater {
        id: users; model: userModel
        Item { property string n: model.name; property string r: model.realName; property string ic: model.icon }
        onItemAdded: root.pickUser()
    }
    onUserIndexChanged: pickUser()
    Repeater {
        id: sessions; model: sessionModel
        Item { property string n: model.name }
    }

    Connections {
        target: sddm
        function onLoginFailed() { root.busy = false; root.status = S.cfg.wrong; pw.text = ""; pw.forceActiveFocus(); shake.restart() }
        function onLoginSucceeded() { root.status = S.cfg.ok }
    }

    Image {
        id: bg; anchors.fill: parent; source: config.background; fillMode: Image.PreserveAspectCrop
        layer.enabled: true
        layer.effect: MultiEffect { blurEnabled: true; blurMax: 40; blur: root.login ? S.cfg.blur / 100 : 0; Behavior on blur { NumberAnimation { duration: 350 } } }
    }
    Rectangle { anchors.fill: parent; color: "#141a38"; opacity: root.login ? 0.35 : 0; Behavior on opacity { NumberAnimation { duration: 350 } } }

    focus: true
    Keys.onPressed: function(e) {
        if (!login) { var t = e.text; open(); if (t.length === 1 && t.charCodeAt(0) > 32 && t.charCodeAt(0) !== 127) pw.text = t; e.accepted = true }
    }
    MouseArea { anchors.fill: parent; onClicked: root.open() }

    // ---- start screen
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: { var d = new Date(); clock.text = Qt.formatTime(d, "HH:mm")
            date.text = Qt.locale(S.cfg.date_locale).toString(d, S.cfg.date_locale === "en_US" ? "dddd, MMMM d" : S.cfg.date_locale === "ko_KR" ? "M월 d일 dddd" : "M月d日 dddd") } }
    Item {
        anchors.fill: parent; opacity: root.login ? 0 : 1; Behavior on opacity { NumberAnimation { duration: 250 } }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter; y: S.cfg.clock_y * root.s
            Text { id: clock; anchors.horizontalCenter: parent.horizontalCenter; color: "white"; style: Text.Outline; styleColor: "#40203050"; font { family: root.ff; pixelSize: 120 * root.s; weight: Font.Black } }
            Text { id: date; anchors.horizontalCenter: parent.horizontalCenter; color: "white"; style: Text.Outline; styleColor: "#40203050"; font { family: root.ff; pixelSize: 30 * root.s; weight: Font.Bold } }
        }
        Rectangle {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 95 * root.s }
            width: startT.width + 70 * root.s; height: 66 * root.s; radius: 8 * root.s; color: "#d0141a38"; border { color: root.mint; width: 3 * root.s }
            Text { id: startT; textFormat: Text.PlainText; anchors.centerIn: parent; text: S.cfg.start_text; color: "white"; font { family: root.ff; pixelSize: 26 * root.s; weight: Font.Black; letterSpacing: 2 }
                SequentialAnimation on opacity { loops: Animation.Infinite; NumberAnimation { to: 0.25; duration: 800 } NumberAnimation { to: 1; duration: 800 } } }
        }
    }

    // ---- login card
    Item {
        id: card; width: 560 * root.s; height: 640 * root.s
        x: (root.width - width) / 2; y: (root.height - height) / 2 + (root.login ? 0 : 60 * root.s)
        opacity: root.login ? 1 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 300 } }
        Behavior on y { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
        transform: Translate { id: tr }
        SequentialAnimation { id: shake
            NumberAnimation { target: tr; property: "x"; to: 16; duration: 50 } NumberAnimation { target: tr; property: "x"; to: -16; duration: 80 }
            NumberAnimation { target: tr; property: "x"; to: 9; duration: 70 } NumberAnimation { target: tr; property: "x"; to: 0; duration: 60 } }
        Rectangle { anchors.fill: parent; radius: 26 * root.s; color: "#f2ffffff"; border { color: "white"; width: 3 * root.s } }
        Rectangle { width: parent.width; height: 92 * root.s; radius: 26 * root.s; color: S.cfg.header
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 26 * root.s; color: parent.color }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width / 2; height: 5 * root.s; color: root.pink }
            Rectangle { anchors { bottom: parent.bottom; right: parent.right } width: parent.width / 2; height: 5 * root.s; color: root.mint }
            Image { anchors.centerIn: parent; source: "logo.png"; height: 56 * root.s; fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true } }
        Column {
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 120 * root.s } spacing: 14 * root.s
            Item {
                width: 160 * root.s; height: width; anchors.horizontalCenter: parent.horizontalCenter
                Image { id: face; anchors.fill: parent; anchors.margins: 6 * root.s; source: root.userIcon !== "" ? root.userIcon : "avatar.png"; onStatusChanged: if (status === Image.Error) source = "avatar.png"
                    fillMode: Image.PreserveAspectCrop; smooth: true; mipmap: true
                    layer.enabled: true; layer.effect: MultiEffect { maskEnabled: true; maskSource: mask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 } }
                Item { id: mask; anchors.fill: face; layer.enabled: true; visible: false; Rectangle { anchors.fill: parent; radius: width / 2; color: "black" } }
                Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border { color: root.mint; width: 5 * root.s } }
            }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: (users.count > 1 ? "‹  " : "") + root.userLabel + (users.count > 1 ? "  ›" : ""); color: root.ink; font { family: root.ff; pixelSize: 30 * root.s; weight: Font.Bold }
                MouseArea { anchors.fill: parent; enabled: users.count > 1; onClicked: root.userIndex = (root.userIndex + 1) % users.count } }
            Rectangle {
                width: 440 * root.s; height: 62 * root.s; radius: 12 * root.s; color: "#eaf1fb"; border { width: 3 * root.s; color: pw.activeFocus ? root.mint : "#c5d3e8" }
                TextInput { id: pw; anchors { fill: parent; leftMargin: 22 * root.s; rightMargin: 22 * root.s } verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password; passwordCharacter: "■"; color: root.pink; selectionColor: root.mint; clip: true; enabled: !root.busy
                    font { family: root.ff; pixelSize: 22 * root.s; letterSpacing: 5 }
                    onAccepted: root.submit()
                    Keys.onEscapePressed: { text = ""; root.status = ""; root.login = false; root.forceActiveFocus() } }
                Text { anchors { left: parent.left; leftMargin: 22 * root.s; verticalCenter: parent.verticalCenter } visible: pw.text === ""; text: S.cfg.password; color: "#8fa3c4"; font { family: root.ff; pixelSize: 21 * root.s } }
            }
            Rectangle {
                width: 440 * root.s; height: 62 * root.s; radius: 12 * root.s; color: ma.containsMouse ? Qt.lighter(root.pink, 1.12) : root.pink; opacity: root.busy ? 0.6 : 1
                Text { anchors.centerIn: parent; text: root.busy ? S.cfg.busy : S.cfg.button; color: "white"; font { family: root.ff; pixelSize: 24 * root.s; weight: Font.Black; letterSpacing: 2 } }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: root.submit() }
            }
            Text { anchors.horizontalCenter: parent.horizontalCenter; height: 28 * root.s; text: root.status !== "" ? root.status : (keyboard.capsLock ? S.cfg.caps : ""); color: "#e0386f"; font { family: root.ff; pixelSize: 19 * root.s; weight: Font.Bold } }
        }
        Text {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 26 * root.s }
            text: S.cfg.session + ": " + (sessions.count > 0 && sessions.itemAt(root.sessionIndex) ? sessions.itemAt(root.sessionIndex).n : "-") + (sessions.count > 1 ? "  ▸" : ""); color: "#6c7fa3"; font { family: root.ff; pixelSize: 18 * root.s; weight: Font.Medium }
            MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: if (sessions.count > 0) root.sessionIndex = (root.sessionIndex + 1) % sessions.count }
        }
    }

    // ---- power
    Row {
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 36 * root.s; bottomMargin: 34 * root.s } spacing: 14 * root.s
        Repeater {
            model: [{ t: S.cfg.sleep, ok: sddm.canSuspend, f: function() { sddm.suspend() } }, { t: S.cfg.restart, ok: sddm.canReboot, f: function() { sddm.reboot() } }, { t: S.cfg.shutdown, ok: sddm.canPowerOff, f: function() { sddm.powerOff() } }]
            Rectangle {
                required property var modelData
                visible: modelData.ok; width: 124 * root.s; height: 48 * root.s; radius: 10 * root.s; color: pm.containsMouse ? root.pink : "#c0141a38"; border { color: "#60ffffff"; width: 1 }
                Text { anchors.centerIn: parent; text: modelData.t; color: "white"; font { family: root.ff; pixelSize: 18 * root.s; weight: Font.Bold } }
                MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; onClicked: modelData.f() }
            }
        }
    }
    Component.onCompleted: { pickUser(); forceActiveFocus() }
}
