"""The draw-list renderer's text colour policy.

Colours are extended sRGB; the renderer works in linear scRGB, like hdr_color.
StyleContext is the colour behind the text: the root's (`Melty.style_context_root`).
"""


def adjust_text_color():
    """The single text-colour policy, executed per glyph pixel on the GPU.

    Edit this function to change text appearance. The suggestion and sampled
    background are linear scRGB. Preserve readable suggestions, otherwise
    move toward black or reference white by the smallest necessary amount.
    Coverage/opacity remain the draw-list renderer's responsibility.
    """
    return """
    uniform sampler2D StyleContext;
    uniform int DynamicStyles;
    uniform float TextContrast;

    vec3 adjust_text_color(vec3 suggestion) {
        vec3 background = texelFetch(StyleContext, ivec2(gl_FragCoord.xy), 0).rgb;
        vec3 weights = vec3(0.2126, 0.7152, 0.0722);
        float behind = max(0.0, dot(background, weights));
        float proposed = max(0.0, dot(suggestion, weights));
        float ratio = (max(behind, proposed) + 0.05) /
                      (min(behind, proposed) + 0.05);
        if (ratio >= TextContrast) return suggestion;

        float dark = (behind + 0.05) / TextContrast - 0.05;
        float light = (behind + 0.05) * TextContrast - 0.05;
        float toDark = dark >= 0.0 && proposed > 0.0
            ? clamp((proposed - dark) / proposed, 0.0, 1.0) : 2.0;
        float toLight = light <= 1.0 && proposed < 1.0
            ? clamp((light - proposed) / (1.0 - proposed), 0.0, 1.0) : 2.0;
        return toDark <= toLight ? mix(suggestion, vec3(0), toDark)
                                : mix(suggestion, vec3(1), toLight);
    }
    """
