import * as THREE from 'three';
import Globe from 'globe.gl';

const DEFAULT_POINTS = [
    { lat: 51.16, lng: 10.45 },
    { lat: 37.09, lng: -95.71 },
    { lat: 52.13, lng: 5.29 },
    { lat: 36.2, lng: 138.25 },
    { lat: 1.35, lng: 103.81 },
    { lat: 56.13, lng: -106.34 },
];

/**
 * @param {{ lat: number, lng: number }[]} [locations]
 */
export function initGlobe(locations) {
    const elem = document.getElementById('globeViz');
    if (!elem) return;

    const width = elem.clientWidth;
    const height = elem.clientHeight;

    const serverLocations =
        Array.isArray(locations) && locations.length > 0
            ? locations
            : DEFAULT_POINTS;

    const myGlobe = Globe()(elem)
        .width(width)
        .height(height)
        .backgroundColor('rgba(0, 0, 0, 0)')
        .showAtmosphere(true)
        .atmosphereColor('#7F77DD')
        .atmosphereAltitude(0.15)
        .globeImageUrl(import.meta.env.BASE_URL + 'earth-night.jpg')
        .showGlobe(true);

    const globeMaterial = myGlobe.globeMaterial();
    globeMaterial.color = new THREE.Color('#9D8EF0');
    globeMaterial.emissive = new THREE.Color('#1B123A');
    globeMaterial.emissiveIntensity = 0.2;

    myGlobe.htmlElementsData(serverLocations).htmlElement(() => {
        const el = document.createElement('div');
        el.className = 'globe-dot';
        return el;
    });

    myGlobe.pointOfView({ lat: 30, lng: 20, altitude: 2.2 });
    myGlobe.controls().autoRotate = true;
    myGlobe.controls().autoRotateSpeed = 2.0;
    myGlobe.controls().enableZoom = false;

    window.addEventListener('resize', () => {
        const newWidth = elem.clientWidth;
        const newHeight = elem.clientHeight;
        myGlobe.width(newWidth).height(newHeight);
    });

    return myGlobe;
}
