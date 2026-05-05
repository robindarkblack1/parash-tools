export function createPlanet4(THREE, scene, position) {
    const dreamMaterial = new THREE.PointsMaterial({
        size: 0.2,
        color: 0x44ffaa,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        opacity: 0.5
    });
    
    const mesh = new THREE.Points(new THREE.SphereGeometry(8, 64, 64), dreamMaterial);
    mesh.position.set(position.x, position.y, position.z);
    scene.add(mesh);

    return { mesh, hudId: 'hud-4', rotationSpeed: 0.001 };
}
