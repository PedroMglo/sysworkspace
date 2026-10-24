import QtQuick
import Quickshell.Io
import qs.Modules.Plugins

// Ajusta apenas o conteúdo da cábula existente. Não substitui a shell do DMS.
PluginComponent {
    id: root
    property var popoutService: null
    property int rowsAdjusted: 0
    property var modalLoader: null

    function shellItem() {
        let item = root.popoutService?.notificationModal;
        while (item?.parent)
            item = item.parent;
        return item;
    }

    function childObjects(item) {
        const result = [];
        for (const name of ["children", "data"]) {
            const list = item[name];
            if (list && typeof list !== "function" && typeof list.length === "number")
                for (let i = 0; i < list.length; ++i)
                    result.push(list[i]);
        }
        for (const child of [item.item, item.contentItem, item.contentLoader?.item])
            if (child && typeof child === "object")
                result.push(child);
        return result;
    }

    function findLoader(item, seen) {
        if (!item || typeof item !== "object" || seen.has(item))
            return null;
        seen.add(item);
        if (item.hyprKeybindsModalLoader)
            return item.hyprKeybindsModalLoader;
        for (const child of childObjects(item)) {
            const found = findLoader(child, seen);
            if (found)
                return found;
        }
        return null;
    }

    IpcHandler {
        target: "atalhos-legiveis"
        function status(): string {
            return JSON.stringify({rows: root.rowsAdjusted,
                hasModal: !!root.modalLoader?.item,
                visible: !!root.modalLoader?.item?.shouldBeVisible});
        }
    }

    function adjustRow(row) {
        const badge = row.children[0];
        const description = row.children[1];
        const key = badge.children[0];
        if (!key || key.text === undefined || description.text === undefined
                || description.wrapMode === undefined || row.objectName === "atalhos-readable-row")
            return;
        row.objectName = "atalhos-readable-row";
        key.elide = Text.ElideNone;
        key.wrapMode = Text.Wrap;
        key.width = Qt.binding(() => Math.min(key.implicitWidth, Math.max(80, row.width * 0.40 - 16)));
        badge.width = Qt.binding(() => key.width + 12);
        badge.height = Qt.binding(() => Math.max(24, key.implicitHeight + 8));
        description.elide = Text.ElideNone;
        description.wrapMode = Text.Wrap;
        description.anchors.leftMargin = Qt.binding(() => badge.width + 16);
        row.height = Qt.binding(() => Math.max(28, badge.height, description.implicitHeight + 8));
        rowsAdjusted++;
    }

    function walk(item, seen) {
        if (!item || typeof item !== "object" || seen.has(item))
            return;
        seen.add(item);
        // A cábula do DMS distribui as categorias por colunas; cada uma precisa
        // de espaço para a descrição, incluindo no painel do portátil a 200%.
        if (item.numColumns !== undefined && item.columnCategories !== undefined
                && item.objectName !== "atalhos-readable-columns") {
            item.objectName = "atalhos-readable-columns";
            item.numColumns = Qt.binding(() => Math.max(1, Math.min(2, Math.floor(item.width / 560))));
        }
        const children = item.children || [];
        if (item.height === 24 && children.length === 2 && children[0].height === 22
                && children[0].children && children[0].children.length
                && children[1].text !== undefined && children[1].wrapMode !== undefined)
            adjustRow(item);
        for (const child of childObjects(item))
            walk(child, seen);
    }

    Timer {
        interval: 250
        repeat: true
        running: true
        onTriggered: {
            if (!root.modalLoader)
                root.modalLoader = root.findLoader(root.shellItem(), new Set());
            if (root.modalLoader?.item?.shouldBeVisible)
                root.walk(root.modalLoader.item, new Set());
        }
    }
}
