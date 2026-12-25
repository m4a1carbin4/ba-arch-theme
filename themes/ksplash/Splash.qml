import QtQuick
import "settings.js" as S
Rectangle {
    id: root
    property int stage
    readonly property real s: Math.min(width / 1920, height / 1080)
    color: "#080a1a"
    Image { anchors.fill: parent; source: "images/bg.png"; fillMode: Image.PreserveAspectCrop }
    Image { source: "images/logo.png"; width: S.cfg.logo_w * root.s; fillMode: Image.PreserveAspectFit; mipmap: true; anchors.horizontalCenter: parent.horizontalCenter; y: S.cfg.logo_y * root.s }
    Repeater {
        model: S.cfg.parts
        Image {
            id: ch
            required property int index
            property real hop: 0
            source: "images/chibi" + index + ".png"; width: S.cfg.sprite_w * root.s; fillMode: Image.PreserveAspectFit; mipmap: true
            x: (root.width - width) / 2; y: (S.cfg.sprite_y - hop) * root.s
            SequentialAnimation on hop { loops: Animation.Infinite
                PauseAnimation { duration: ch.index * 140 }
                NumberAnimation { to: S.cfg.hop; duration: 220; easing.type: Easing.OutQuad }
                NumberAnimation { to: 0; duration: 220; easing.type: Easing.InQuad }
                PauseAnimation { duration: Math.max(0, S.cfg.parts * 140 + 140 - ch.index * 140) } }
        }
    }
    Row {
        id: bar; spacing: 6 * root.s; anchors.horizontalCenter: parent.horizontalCenter; y: 900 * root.s
        Repeater { model: 24
            Rectangle { required property int index; width: 22 * root.s; height: width
                color: index < root.stage * 4 ? S.cfg.bar[index] : "#26304e" } }
    }
    Text { text: S.cfg.loading + "..."; color: "white"; x: bar.x; y: 936 * root.s; font { family: "Noto Sans CJK KR"; pixelSize: 26 * root.s; weight: Font.Black } }
}
