/* 房源对比功能 */
(function () {
    "use strict";
    var STORAGE_KEY = "compare_list";
    var MAX_COMPARE = 4;
    var bar = null;

    function getList() {
        try {
            return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
        } catch (e) { return []; }
    }

    function saveList(list) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
    }

    function isInList(id) {
        return getList().indexOf(id) !== -1;
    }

    function toggleCompare(id) {
        var list = getList();
        var idx = list.indexOf(id);
        if (idx !== -1) {
            list.splice(idx, 1);
        } else {
            if (list.length >= MAX_COMPARE) {
                list.shift();
            }
            list.push(id);
        }
        saveList(list);
        updateAllCheckboxes();
        updateBar();
    }

    function updateAllCheckboxes() {
        var list = getList();
        document.querySelectorAll(".compare-toggle").forEach(function (cb) {
            var id = parseInt(cb.getAttribute("data-listing-id"), 10);
            cb.checked = list.indexOf(id) !== -1;
            // 更新详情页按钮文字和样式
            var detailBtn = document.getElementById("compare-detail-btn");
            if (detailBtn) {
                if (list.indexOf(id) !== -1) {
                    detailBtn.textContent = "\u2714 \u5df2\u52a0\u5165\u5bf9\u6bd4";
                    detailBtn.className = "button compare-added";
                } else {
                    detailBtn.textContent = "\u2194 \u52a0\u5165\u5bf9\u6bd4";
                    detailBtn.className = "button ghost";
                }
            }
        });
    }

    function createCompareBar() {
        bar = document.createElement("div");
        bar.id = "compare-bar";
        bar.className = "compare-bar";
        bar.innerHTML =
            '<div class="compare-bar-inner">' +
                '<span id="compare-count" class="compare-count">0</span>' +
                '<span class="compare-label">\u5df2\u9009\u623f\u6e90\uff0c\u53ef\u5f00\u59cb\u5bf9\u6bd4</span>' +
                '<div class="compare-bar-actions">' +
                    '<a id="compare-go" class="button primary small" href="#">\u5f00\u59cb\u5bf9\u6bd4</a>' +
                    '<button id="compare-clear" class="button ghost small">\u6e05\u7a7a</button>' +
                '</div>' +
            '</div>';
        document.body.appendChild(bar);

        document.getElementById("compare-clear").addEventListener("click", function () {
            saveList([]);
            updateAllCheckboxes();
            updateBar();
        });
    }

    function updateBar() {
        if (!bar) createCompareBar();
        var list = getList();
        var count = list.length;
        document.getElementById("compare-count").textContent = count;
        if (count >= 2) {
            bar.classList.add("is-active");
            document.getElementById("compare-go").href = "/compare?ids=" + list.join(",");
        } else if (count === 1) {
            bar.classList.add("is-active");
            document.getElementById("compare-go").href = "#";
            document.getElementById("compare-go").style.pointerEvents = "none";
            document.getElementById("compare-go").style.opacity = "0.5";
        } else {
            bar.classList.remove("is-active");
            document.getElementById("compare-go").style.pointerEvents = "";
            document.getElementById("compare-go").style.opacity = "";
        }
    }

    // 初始化
    document.addEventListener("DOMContentLoaded", function () {
        updateAllCheckboxes();
        updateBar();

        // 卡片页的对比勾选框
        document.querySelectorAll(".compare-toggle").forEach(function (cb) {
            cb.addEventListener("change", function () {
                var id = parseInt(cb.getAttribute("data-listing-id"), 10);
                toggleCompare(id);
            });
        });

        // 详情页对比按钮
        var detailBtn = document.getElementById("compare-detail-btn");
        if (detailBtn) {
            var detailId = parseInt(detailBtn.getAttribute("data-listing-id"), 10);
            detailBtn.addEventListener("click", function (e) {
                e.preventDefault();
                toggleCompare(detailId);
            });
            updateAllCheckboxes();
        }
    });
})();
