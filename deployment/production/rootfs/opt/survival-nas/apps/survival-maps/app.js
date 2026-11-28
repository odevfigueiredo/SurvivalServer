const protocol = new pmtiles.Protocol();
maplibregl.addProtocol("pmtiles", protocol.tile);

const origin = location.origin;
const region = document.getElementById("region");
const theme = document.getElementById("theme");
const status = document.getElementById("status");
const download = document.getElementById("download");

const catalog = [
    {
        id: "mundo",
        name: "Mundo",
        center: [-44, -15],
        zoom: 2,
        maxZoom: 5
    },
    {
        id: "rio-de-janeiro",
        name: "Rio de Janeiro",
        center: [-42.8, -22.4],
        zoom: 8,
        maxZoom: 15
    },
    {
        id: "brasil",
        name: "Brasil",
        center: [-52, -14],
        zoom: 4,
        maxZoom: 15
    },
    {
        id: "america-do-sul",
        name: "América do Sul",
        center: [-60, -20],
        zoom: 3,
        maxZoom: 12
    }
];

let map;

function makeStyle(item, flavor) {
    const style = {
        version: 8,
        glyphs: origin +
            "/assets/fonts/{fontstack}/{range}.pbf",
        sprite: origin +
            "/assets/sprites/v4/" + flavor,
        sources: {
            survival: {
                type: "vector",
                url: "pmtiles://" + origin +
                    "/tiles/" + item.id + ".pmtiles",
                attribution:
                    "© OpenStreetMap contributors | Protomaps"
            }
        },
        layers: basemaps.layers(
            "survival",
            basemaps.namedFlavor(flavor),
            {lang: "pt"}
        )
    };
    return window.SurvivalTerrain.decorate(style, item, flavor);
}

function selected() {
    return catalog.find(x => x.id === region.value);
}

function switchRegion() {
    const item = selected();
    if (!item || !map) return;

    status.textContent = "Carregando mapa...";

    map.setStyle(makeStyle(item, theme.value), {diff:false});
    map.setMaxZoom((item.id === "rio-de-janeiro" ? 22 : item.maxZoom + 2));

    map.jumpTo({
        center: item.center,
        zoom: item.zoom
    });

    download.href = "/tiles/" + item.id + ".pmtiles";
}

async function initialize() {
    await window.SurvivalTerrain.prepare();
    for (const item of catalog) {
        try {
            const response = await fetch(
                "/tiles/" + item.id + ".pmtiles",
                {method: "HEAD", cache: "no-store"}
            );

            if (response.ok) {
                region.add(new Option(item.name, item.id));
            }
        } catch (error) {
            console.warn(error);
        }
    }

    if ([...region.options].some(o => o.value === "rio-de-janeiro")) {
        region.value = "rio-de-janeiro";
    }
    const item = selected();

    if (!item) {
        status.textContent = "Nenhum mapa disponível.";
        return;
    }

    map = new maplibregl.Map({
        container: "map",
        style: makeStyle(item, theme.value),
        center: item.center,
        zoom: item.zoom,
        maxZoom: (item.id === "rio-de-janeiro" ? 22 : item.maxZoom + 2)
    });

    map.addControl(
        new maplibregl.NavigationControl(),
        "top-right"
    );

    map.addControl(
        new maplibregl.ScaleControl({unit: "metric"}),
        "bottom-left"
    );

    const gpsControl = new maplibregl.GeolocateControl({
        positionOptions: {enableHighAccuracy: true},
        trackUserLocation: true
    });
    map.addControl(gpsControl, "top-right");

    map.on("move", () => {
        const p = map.getCenter();

        document.getElementById("coordinates").textContent =
            "Lat: " + p.lat.toFixed(5) +
            " | Lon: " + p.lng.toFixed(5) +
            " | Zoom: " + map.getZoom().toFixed(1);
    });

    map.on("idle", () => {
        status.textContent = "Mapa local • Offline";
    });

    map.on("error", e => {
        console.error(e);
        status.textContent =
            "Erro ao carregar recurso cartográfico.";
    });

    region.addEventListener("change", switchRegion);

    theme.addEventListener("change", () => {
        map.setStyle(makeStyle(selected(), theme.value), {diff:false});
    });

    download.href = "/tiles/" + item.id + ".pmtiles";
    window.SurvivalPlaces.attach(map, region, gpsControl, switchRegion);
    window.SurvivalTerrain.attach(map, region, theme, makeStyle, selected);
}

initialize().catch(error => {
    console.error(error);
    status.textContent = "Falha na inicialização.";
});
