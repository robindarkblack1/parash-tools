export function createPlanet2(THREE, scene, position) {
    // This function forges the living crystal world.
    // It uses a CubeCamera for real-time refraction and a custom shader
    // with Ray Marching to render a 3D Menger Sponge fractal inside the planet.

    // A CubeCamera captures the 6 faces of the surrounding environment for refraction.
    const cubeRenderTarget = new THREE.WebGLCubeRenderTarget(256, {
        format: THREE.RGBAFormat,
        generateMipmaps: true,
        minFilter: THREE.LinearMipmapLinearFilter
    });
    const cubeCamera = new THREE.CubeCamera(1, 1000, cubeRenderTarget);

    // This is a high-end physical material that allows for realistic transparency and refraction.
    const crystalMaterial = new THREE.MeshPhysicalMaterial({
        color: 0xaa88ff,
        roughness: 0.05,
        metalness: 0.1,
        transmission: 1.0, // Fully transparent
        ior: 1.8, // Index of Refraction
        thickness: 1.5,
        specularIntensity: 1.0,
        envMap: cubeRenderTarget.texture, // Real-time refraction map
    });

    // onBeforeCompile is a divine hook that lets us inject our custom GLSL code.
    crystalMaterial.onBeforeCompile = (shader) => {
        // We pass our custom uniforms to the shader for animation and positioning.
        shader.uniforms.uTime = { value: 0 };
        shader.uniforms.uModelMatrix = { value: new THREE.Matrix4() };

        // We must modify the vertex shader to pass the world position to the fragment shader.
        shader.vertexShader = `
            varying vec3 vWorldPosition;
            ${shader.vertexShader}
        `.replace(
            `#include <begin_vertex>`,
            `#include <begin_vertex>
                vWorldPosition = (modelMatrix * vec4(position, 1.0)).xyz;
            `
        );

        // We insert our custom GLSL code at the end of the fragment shader.
        shader.fragmentShader = `
            uniform float uTime;
            uniform mat4 uModelMatrix; // We need the model's matrix to know its world position
            
            // Varyings passed from the vertex shader
            varying vec3 vWorldPosition;

            // --- Divine Scripture for the 3D Fractal Core & Surface Veins ---
            
            // CORRECTED: A robust, standard, and self-contained 2D Simplex Noise implementation.
            vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
            vec2 mod289(vec2 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
            vec3 permute(vec3 x) { return mod289(((x*34.0)+1.0)*x); }

            float snoise(vec2 v) {
                const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
                vec2 i  = floor(v + dot(v, C.yy) );
                vec2 x0 = v - i + dot(i, C.xx);
                vec2 i1 = (x0.x > x0.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
                vec4 x12 = x0.xyxy + C.xxzz;
                x12.xy -= i1;
                i = mod289(i);
                vec3 p = permute( permute( i.y + vec3(0.0, i1.y, 1.0 )) + i.x + vec3(0.0, i1.x, 1.0 ));
                vec3 m = max(0.5 - vec3(dot(x0,x0), dot(x12.xy,x12.xy), dot(x12.zw,x12.zw)), 0.0);
                m = m*m;
                m = m*m;
                vec3 x = 2.0 * fract(p * C.www) - 1.0;
                vec3 h = abs(x) - 0.5;
                vec3 ox = floor(x + 0.5);
                vec3 a0 = x - ox;
                m *= 1.79284291400159 - 0.85373472095314 * ( a0*a0 + h*h );
                vec3 g;
                g.x  = a0.x  * x0.x  + h.x  * x0.y;
                g.yz = a0.yz * x12.xz + h.yz * x12.yw;
                return 130.0 * dot(m, g);
            }
            
            // Signed Distance Function for a box, a building block of our structure.
            float sdBox( vec3 p, vec3 b ) {
              vec3 q = abs(p) - b;
              return length(max(q,0.0)) + min(max(q.x,max(q.y,q.z)),0.0);
            }

            // This function defines the shape of our Menger Sponge fractal.
            float map(vec3 p) {
                float angle = uTime * 0.2;
                mat2 rot = mat2(cos(angle), -sin(angle), sin(angle), cos(angle));
                p.xz = rot * p.xz;
                p.xy = rot * p.xy;
                float d = sdBox(p, vec3(4.0));
                float s = 1.0;
                for( int m=0; m<4; m++ ) {
                    vec3 a = mod( p*s, 2.0 )-1.0;
                    s *= 3.0;
                    vec3 r = abs(1.0 - 3.0*abs(a));
                    float da = max(r.x,r.y);
                    float db = max(r.y,r.z);
                    float dc = max(r.z,r.x);
                    float c = (min(da,min(db,dc))-1.0)/s;
                    d = max(d,c);
                }
                return d;
            }

            // --- Ray Marching Algorithm ---
            vec4 rayMarch(vec3 ro, vec3 rd) {
                float t = 0.0;
                vec4 col = vec4(0.0);
                for(int i = 0; i < 64; i++) {
                    vec3 p = ro + rd * t;
                    float d = map(p);
                    if (d < 0.001) {
                        float pulse = sin(uTime * 3.0 + p.y * 5.0) * 0.5 + 0.5;
                        vec3 hitColor = vec3(0.8, 0.7, 1.0) * pulse;
                        col = vec4(hitColor, 1.0) * (1.0 - t * 0.1);
                        break;
                    }
                    t += d * 0.5;
                    if (t > 10.0) break;
                }
                return col;
            }

            ${shader.fragmentShader}
        `.replace(
            `#include <dithering_fragment>`,
            `#include <dithering_fragment>

                // --- 3D Fractal Core Calculation ---
                vec3 ro = (inverse(uModelMatrix) * vec4(cameraPosition, 1.0)).xyz;
                vec3 rd = normalize(vWorldPosition - cameraPosition);
                rd = (inverse(uModelMatrix) * vec4(rd, 0.0)).xyz;
                vec4 fractal_color = rayMarch(ro, rd);

                // --- Flowing Data Veins on the Surface ---
                vec2 data_uv = vWorldPosition.xy * 0.5 + uTime * 0.05;
                float data_noise = snoise(data_uv);
                data_noise = smoothstep(0.8, 0.85, data_noise); // Sharp veins
                vec3 data_color = vec3(0.7, 0.5, 1.0) * data_noise;

                // We blend our divine effects with the final refracted color.
                gl_FragColor.rgb = mix(gl_FragColor.rgb, fractal_color.rgb, fractal_color.a);
                gl_FragColor.rgb += data_color;
            `
        );
        
        // This is a reference to the uniform we created, so we can update it from our main script.
        crystalMaterial.userData.shader = shader;
    };

    const mesh = new THREE.Mesh(new THREE.IcosahedronGeometry(6, 4), crystalMaterial);
    mesh.position.set(position.x, position.y, position.z);
    scene.add(mesh);

    // The atmosphere gives the planet a soft, ethereal glow.
    const atmosphereMaterial = new THREE.ShaderMaterial({
        vertexShader: `varying vec3 vNormal; void main() { vNormal = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: `varying vec3 vNormal; void main() { float intensity = pow(0.7 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 2.0); gl_FragColor = vec4(0.5, 0.3, 1.0, 1.0) * intensity; }`,
        blending: THREE.AdditiveBlending,
        side: THREE.BackSide
    });
    const atmosphere = new THREE.Mesh(new THREE.SphereGeometry(6 * 1.1, 64, 64), atmosphereMaterial);
    mesh.add(atmosphere);

    // The update function is crucial for real-time refraction and animation.
    const update = (renderer, scene) => {
        mesh.visible = false; // Hide the planet itself to render the background
        cubeCamera.position.copy(mesh.position);
        cubeCamera.update(renderer, scene);
        mesh.visible = true; // Show it again with the new refraction map

        // We also update the custom uniforms in the shader for animations.
        if (crystalMaterial.userData.shader) {
            crystalMaterial.userData.shader.uniforms.uTime.value += 0.01;
            // We must update the model matrix uniform for correct ray marching calculations.
            crystalMaterial.userData.shader.uniforms.uModelMatrix.value = mesh.matrixWorld;
        }
    };

    return { mesh, hudId: 'hud-2', rotationSpeed: 0.001, update };
}
