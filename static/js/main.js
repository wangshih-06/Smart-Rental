document.addEventListener("DOMContentLoaded", () => {
    /* --- 汉堡菜单 --- */
    const hamburger = document.getElementById("hamburger");
    const navMenu = document.getElementById("nav-menu");
    const navOverlay = document.getElementById("nav-overlay");
    function openMenu(){
        hamburger.classList.add("active");
        hamburger.setAttribute("aria-expanded","true");
        navMenu.classList.add("is-open");
        navOverlay.classList.add("is-visible");
        document.body.style.overflow="hidden";
    }
    function closeMenu(){
        hamburger.classList.remove("active");
        hamburger.setAttribute("aria-expanded","false");
        navMenu.classList.remove("is-open");
        navOverlay.classList.remove("is-visible");
        document.body.style.overflow="";
    }
    if(hamburger&&navMenu&&navOverlay){
        hamburger.addEventListener("click",()=>{navMenu.classList.contains("is-open")?closeMenu():openMenu()});
        navOverlay.addEventListener("click",closeMenu);
        navMenu.querySelectorAll("a").forEach(l=>l.addEventListener("click",closeMenu));
        document.addEventListener("keydown",e=>{if(e.key==="Escape"&&navMenu.classList.contains("is-open"))closeMenu()});
    }
    /* --- 汉堡菜单结束 --- */

    const reveals = document.querySelectorAll(".reveal");
    const pendingMaps = [];  // 等待 reveal 动画完成后再初始化的地图

    const revealObserver = new IntersectionObserver(
        (entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    revealObserver.unobserve(entry.target);
                    // 容器变为可见后，初始化其内部的地图
                    const maps = entry.target.querySelectorAll(".detail-map, .listing-map");
                    maps.forEach(function (el) {
                        // 避免重复初始化
                        if (el._leaflet_id) return;
                        if (el.classList.contains("detail-map")) initDetailMap(el);
                        else if (el.classList.contains("listing-map")) initListingMap(el);
                    });
                }
            });
        },
        { threshold: 0.14 }
    );

    reveals.forEach((node) => revealObserver.observe(node));

    document.querySelectorAll("[data-count]").forEach((el) => {
        const target = Number(el.dataset.count || 0);
        const duration = 900;
        const start = performance.now();

        const tick = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            const value = Math.floor(target * (1 - Math.pow(1 - progress, 3)));
            el.textContent = value.toLocaleString();
            if (progress < 1) requestAnimationFrame(tick);
        };

        requestAnimationFrame(tick);
    });

    const buildPopup = (item) => `
        <div class="map-popup">
            <strong>${item.title}</strong>
            <span>${item.region} · ${item.layout}</span>
            <span>￥${item.rent}/月</span>
            <a href="${item.url}">查看详情</a>
        </div>
    `;

    var TILE_URL = "https://{s}.tile.openstreetmap.de/{z}/{x}/{y}.png";

    function initListingMap(el) {
        const points = JSON.parse(el.dataset.mapPoints || "[]").filter(function (item) { return item.latitude && item.longitude; });
        if (!points.length) {
            el.innerHTML = "<p class='empty'>当前房源还没有可展示的地图坐标。</p>";
            return;
        }
        var map = L.map(el, { scrollWheelZoom: false });
        L.tileLayer(TILE_URL, {
            maxZoom: 19,
            attribution: '&copy; OpenStreetMap contributors',
        }).addTo(map);
        var markers = points.map(function (item) {
            var marker = L.marker([item.latitude, item.longitude]).addTo(map);
            marker.bindPopup(buildPopup(item));
            return marker;
        });
        var group = L.featureGroup(markers);
        map.fitBounds(group.getBounds().pad(0.18));
        map.whenReady(function () {
            setTimeout(function () { map.invalidateSize(); }, 200);
        });
    }

    function initDetailMap(el) {
        var point = JSON.parse(el.dataset.mapPoint || "{}");
        if (!point.latitude || !point.longitude) {
            el.innerHTML = "<p class='empty'>当前房源暂时没有地图坐标。</p>";
            return;
        }
        var map = L.map(el, { scrollWheelZoom: false });
        L.tileLayer(TILE_URL, {
            maxZoom: 19,
            attribution: '&copy; OpenStreetMap contributors',
        }).addTo(map);
        var marker = L.marker([point.latitude, point.longitude]).addTo(map);
        marker.bindPopup(buildPopup(point)).openPopup();
        map.setView([point.latitude, point.longitude], 14);
        map.whenReady(function () {
            setTimeout(function () { map.invalidateSize(); }, 200);
        });
    }

    // 不在 .reveal 内的地图直接初始化
    document.querySelectorAll(".listing-map:not(.reveal .listing-map), .detail-map:not(.reveal .detail-map)").forEach(function (el) {
        if (el.classList.contains("detail-map")) initDetailMap(el);
        else initListingMap(el);
    });
});
