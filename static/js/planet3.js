export function createPlanet3(THREE, scene, position) {
    const dataMaterial = new THREE.MeshBasicMaterial({ color: 0xffff88, wireframe: true });
    
    const group = new THREE.Group();
    const planet = new THREE.Mesh(new THREE.SphereGeometry(4, 64, 64), dataMaterial);
    group.add(planet);

    const ring = new THREE.Mesh(new THREE.TorusGeometry(7, 0.5, 2, 100), dataMaterial);
    ring.rotation.x = Math.PI * 0.5;
    group.add(ring);
    
    group.position.set(position.x, position.y, position.z);
    scene.add(group);

    return { mesh: group, hudId: 'hud-3', rotationSpeed: 0.003 };
}
