import * as THREE from 'three';

let nebulaScene, nebulaCamera, nebulaRenderer, nebulaParticles;
let targetX = 0, targetY = 0;
let windowHalfX = window.innerWidth / 2;
let windowHalfY = window.innerHeight / 2;
let animId = null;
let isAnimating = false;
let clock = new THREE.Clock();

export function initNebula() {
    const canvas = document.getElementById('nebulaCanvas');
    if (!canvas) return;

    nebulaRenderer = new THREE.WebGLRenderer({ 
        canvas: canvas, 
        alpha: false, 
        antialias: true 
    });
    nebulaRenderer.setClearColor(0x0D0B1A, 1);
    nebulaRenderer.setSize(window.innerWidth, window.innerHeight);
    nebulaRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

    nebulaScene = new THREE.Scene();
    
    nebulaCamera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 2000);
    nebulaCamera.position.z = 400;

    const particleCount = 12000;
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array(particleCount * 3);
    const colors = new Float32Array(particleCount * 3);

    const color1 = new THREE.Color('#7F77DD'); // Purple
    const color2 = new THREE.Color('#8A81FF'); // Bright Neon
    const color3 = new THREE.Color('#5DCAA5'); // Green

    for (let i = 0; i < particleCount; i++) {
        // Galaxy Disc Distribution
        const radius = Math.random() * Math.random() * 700; 
        const angle = Math.random() * Math.PI * 2;
        
        // Spread on Y axis based on distance from center (thicker in middle)
        const ySpread = (Math.random() - 0.5) * (120 - (radius / 700) * 100) + (Math.random() - 0.5) * 50;

        let x = Math.cos(angle) * radius;
        let y = ySpread;
        let z = Math.sin(angle) * radius;

        // Create a generic background cloud for depth
        if (Math.random() > 0.7) {
            x = (Math.random() - 0.5) * 1200;
            y = (Math.random() - 0.5) * 1200;
            z = (Math.random() - 0.5) * 1200;
        }

        positions[i * 3] = x;
        positions[i * 3 + 1] = y;
        positions[i * 3 + 2] = z;

        let mixedColor = color1.clone();
        const randColor = Math.random();
        if (randColor > 0.85) mixedColor = color3.clone();      
        else if (randColor > 0.4) mixedColor = color2.clone();  

        colors[i * 3] = mixedColor.r;
        colors[i * 3 + 1] = mixedColor.g;
        colors[i * 3 + 2] = mixedColor.b;
    }

    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));

    // Generate circular texture programmatically to avoid CORS issues
    const particleCanvas = document.createElement('canvas');
    particleCanvas.width = 32;
    particleCanvas.height = 32;
    const ctx = particleCanvas.getContext('2d');
    const gradient = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
    gradient.addColorStop(0, 'rgba(255,255,255,1)');
    gradient.addColorStop(0.3, 'rgba(255,255,255,0.7)');
    gradient.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 32, 32);
    const particleTexture = new THREE.CanvasTexture(particleCanvas);

    const material = new THREE.PointsMaterial({
        size: 4, 
        vertexColors: true,
        map: particleTexture,
        transparent: true,
        opacity: 0.7,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        sizeAttenuation: true
    });

    nebulaParticles = new THREE.Points(geometry, material);
    nebulaParticles.rotation.x = 0.5;
    nebulaParticles.rotation.z = 0.2;
    nebulaScene.add(nebulaParticles);

    function onMouseMove(event) {
        targetX = (event.clientX - windowHalfX) * 0.5;
        targetY = (event.clientY - windowHalfY) * 0.5;
    }

    function onDeviceOrientation(event) {
        if (event.beta !== null && event.gamma !== null) {
            targetX = event.gamma * 2; 
            targetY = (event.beta - 90) * 2;
        }
    }

    function onResize() {
        windowHalfX = window.innerWidth / 2;
        windowHalfY = window.innerHeight / 2;
        if (nebulaCamera) {
            nebulaCamera.aspect = window.innerWidth / window.innerHeight;
            nebulaCamera.updateProjectionMatrix();
        }
        if (nebulaRenderer) nebulaRenderer.setSize(window.innerWidth, window.innerHeight);
    }

    document.addEventListener('mousemove', onMouseMove);
    if (window.DeviceOrientationEvent) {
        window.addEventListener('deviceorientation', onDeviceOrientation);
    }
    window.addEventListener('resize', onResize);

    isAnimating = true;
    animateNebula();
}

export function stopNebula() {
    isAnimating = false;
    if (animId) cancelAnimationFrame(animId);
}

function animateNebula() {
    if (!isAnimating) return;
    animId = requestAnimationFrame(animateNebula);
    
    const delta = clock.getDelta();

    if (nebulaParticles) {
        nebulaParticles.rotation.y += delta * 0.05;
        nebulaParticles.rotation.z += delta * 0.01;
    }

    if (nebulaCamera) {
        nebulaCamera.position.x += (targetX - nebulaCamera.position.x) * 0.02;
        nebulaCamera.position.y += (-targetY - nebulaCamera.position.y) * 0.02;
        nebulaCamera.lookAt(nebulaScene.position);
    }

    if (nebulaRenderer && nebulaScene && nebulaCamera) {
        nebulaRenderer.render(nebulaScene, nebulaCamera);
    }
}
