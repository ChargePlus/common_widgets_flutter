import 'package:material_ui/material_ui.dart';

/// {@template not_available_text}
/// Shows [label] as a "not available" placeholder: the surrounding text
/// style in the theme's muted `onSurfaceVariant` colour.
///
/// The style comes from the nearest [DefaultTextStyle], which a [Material]
/// or a [ListTile] slot sets from [ThemeData.textTheme], so the placeholder
/// keeps the theme font and the size of the text around it. Any field the
/// ambient style leaves unset comes from [TextTheme.bodyMedium].
/// The ambient alignment, wrapping, overflow, maximum lines, text width
/// basis, and text height behavior are preserved. An ambient foreground
/// paint is recoloured to the muted colour, and its shader, colour
/// filter, colour inversion and blend mode are dropped; a colour set on
/// the label's own style does not apply under it.
///
/// ```dart
/// ListTile(
///   title: NotAvailableText(label: Text(l10n.notAvailableLabel)),
/// )
/// ```
/// {@endtemplate}
class NotAvailableText extends StatelessWidget {
  /// {@macro not_available_text}
  const NotAvailableText({required this.label, super.key});

  /// The placeholder content, usually a [Text].
  final Widget label;

  @override
  Widget build(BuildContext context) => _NotAvailableTextStyle(label: label);
}

class _NotAvailableTextStyle extends StatefulWidget {
  const _NotAvailableTextStyle({required this.label});

  final Widget label;

  @override
  State<_NotAvailableTextStyle> createState() => _NotAvailableTextStyleState();
}

class _NotAvailableTextStyleState extends State<_NotAvailableTextStyle> {
  (Paint, Color)? _foregroundInputs;
  Paint? _mutedForeground;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ambient = DefaultTextStyle.of(context);
    final style = (theme.textTheme.bodyMedium ?? const TextStyle()).merge(
      ambient.style,
    );
    final muted = theme.colorScheme.onSurfaceVariant;
    final foreground = style.foreground;

    final foregroundInputs = foreground == null ? null : (foreground, muted);
    if (foregroundInputs != _foregroundInputs) {
      _foregroundInputs = foregroundInputs;
      _mutedForeground = foreground == null
          ? null
          : (Paint.from(foreground)
              ..color = muted
              ..shader = null
              ..colorFilter = null
              ..invertColors = false
              ..blendMode = BlendMode.srcOver);
    }

    return AnimatedDefaultTextStyle(
      style: foreground == null
          ? style.copyWith(color: muted)
          : style.copyWith(foreground: _mutedForeground),
      textAlign: ambient.textAlign,
      softWrap: ambient.softWrap,
      overflow: ambient.overflow,
      maxLines: ambient.maxLines,
      textWidthBasis: ambient.textWidthBasis,
      textHeightBehavior: ambient.textHeightBehavior,
      duration: const Duration(milliseconds: 200),
      child: widget.label,
    );
  }
}
