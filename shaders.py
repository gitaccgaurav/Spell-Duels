"""GPU programs that give the spells their moving fire, water and energy.

Written for GLSL 1.20, which Panda3D's default mode on macOS supports.
"""
from panda3d.core import Shader

VERTEX = """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
varying vec2 uv;
void main() {
    uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""

HEADER = """
#version 120
uniform float time;
uniform float fade;
uniform float progress;
uniform vec3 tint;
varying vec2 uv;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
// noise that joins up seamlessly when u goes from 1 back to 0
float ring_noise(float u, float v, float scale) {
    float a = u * 6.28318;
    return noise(vec2(cos(a), sin(a)) * scale * 0.5 + vec2(v, v * 0.7));
}
float fbm(float u, float v) {
    return 0.55 * ring_noise(u, v, 6.0) + 0.3 * ring_noise(u, v * 2.1, 13.0)
         + 0.15 * ring_noise(u, v * 4.3, 27.0);
}
"""

FIRE = """
void main() {
    float n = fbm(uv.x + uv.y * 0.25, uv.y * 4.0 - time * 3.5);
    float heat = clamp(n * 1.9 - uv.y * 1.05 + 0.15, 0.0, 1.0);
    vec3 colour = mix(vec3(0.7, 0.05, 0.0), vec3(1.0, 0.45, 0.0), smoothstep(0.1, 0.5, heat));
    colour = mix(colour, vec3(1.0, 0.95, 0.6), smoothstep(0.55, 0.95, heat));
    gl_FragColor = vec4(colour, smoothstep(0.03, 0.4, heat) * fade);
}
"""

WATER = """
void main() {
    float n = fbm(uv.x * 1.0 + uv.y * 0.6 - time * 0.35, uv.y * 7.0 - time * 4.0);
    float foam = smoothstep(0.55, 0.8, n);
    vec3 colour = mix(vec3(0.0, 0.18, 0.75), vec3(0.05, 0.75, 1.0), smoothstep(0.25, 0.6, n));
    colour = mix(colour, vec3(0.92, 1.0, 1.0), foam);
    float ends = smoothstep(0.0, 0.18, uv.y) * smoothstep(1.0, 0.9, uv.y);
    gl_FragColor = vec4(colour, (0.55 + 0.45 * foam) * ends * fade);
}
"""

SHOCK = """
void main() {
    vec2 p = uv * 2.0 - 1.0;
    float r = length(p);
    float a = atan(p.y, p.x) / 6.28318 + 0.5;
    float ragged = fbm(a, time * 2.0) * 0.16;
    float ring = smoothstep(0.2, 0.0, abs(r + ragged - 0.08 - progress * 0.88));
    float inner = smoothstep(progress, 0.0, r) * 0.25;
    gl_FragColor = vec4(mix(tint, vec3(1.0), ring * ring * 0.6), (ring + inner) * fade * step(r, 1.0));
}
"""

VORTEX = """
void main() {
    vec2 p = uv * 2.0 - 1.0;
    float r = length(p);
    float a = atan(p.y, p.x) / 6.28318 + 0.5;
    float swirl = fbm(a + r * 0.9 - time * 0.6, r * 5.0 + time * 1.5);
    float arms = pow(0.5 + 0.5 * sin(a * 31.4159 + r * 14.0 - time * 9.0), 3.0);
    float glow = smoothstep(1.0, 0.35, r) * smoothstep(0.16, 0.34, r);
    float rim = smoothstep(0.09, 0.0, abs(r - 0.29));
    vec3 colour = mix(tint, vec3(1.0, 0.55, 0.85), rim + swirl * 0.3);
    colour = mix(colour, vec3(1.0), rim * rim);
    float alpha = (glow * (swirl * 0.9 + arms * 0.6) + rim) * fade;
    gl_FragColor = vec4(colour, clamp(alpha, 0.0, 1.0));
}
"""


def load(fragment):
    return Shader.make(Shader.SL_GLSL, VERTEX, HEADER + fragment)