import 'package:common_widgets_flutter/common_widgets_flutter.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _themeFont = 'ThemeFont';

RichText _renderedText(WidgetTester tester, Finder text) {
  return tester.widget<RichText>(
    find.descendant(of: text, matching: find.byType(RichText)),
  );
}

TextStyle _renderedStyle(WidgetTester tester, Finder text) =>
    _renderedText(tester, text).text.style!;

Future<void> _expectTextContrast(WidgetTester tester, Widget tree) async {
  final semantics = tester.ensureSemantics();
  try {
    await tester.pumpWidget(tree);
    await expectLater(tester, meetsGuideline(textContrastGuideline));
  } finally {
    semantics.dispose();
  }
}

void main() {
  group('NotAvailableText', () {
    testWidgets('renders provided label', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(body: NotAvailableText(label: Text('N/A'))),
        ),
      );

      expect(find.text('N/A'), findsOneWidget);
    });

    testWidgets('matches the surrounding text, in the muted colour', (
      tester,
    ) async {
      final theme = ThemeData(fontFamily: _themeFont);
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: const Scaffold(
            body: Column(
              children: [
                Text('body'),
                NotAvailableText(label: Text('body N/A')),
                ListTile(title: Text('title')),
                ListTile(title: NotAvailableText(label: Text('title N/A'))),
              ],
            ),
          ),
        ),
      );

      for (final (sibling, placeholder) in [
        ('body', 'body N/A'),
        ('title', 'title N/A'),
      ]) {
        final expected = _renderedStyle(tester, find.text(sibling));
        final actual = _renderedStyle(tester, find.text(placeholder));

        expect(actual.fontFamily, _themeFont);
        expect(actual.fontSize, expected.fontSize);
        expect(actual.fontWeight, expected.fontWeight);
        expect(actual.height, expected.height);
        expect(actual.color, theme.colorScheme.onSurfaceVariant);
      }
    });

    testWidgets('keeps the ambient text layout', (tester) async {
      final theme = ThemeData();
      const heightBehavior = TextHeightBehavior(
        applyHeightToFirstAscent: false,
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: const Scaffold(
            body: DefaultTextStyle(
              style: TextStyle(),
              textAlign: TextAlign.end,
              softWrap: false,
              overflow: TextOverflow.ellipsis,
              maxLines: 2,
              textWidthBasis: TextWidthBasis.longestLine,
              textHeightBehavior: heightBehavior,
              child: NotAvailableText(label: Text('N/A')),
            ),
          ),
        ),
      );

      final rendered = _renderedText(tester, find.text('N/A'));
      expect(rendered.textAlign, TextAlign.end);
      expect(rendered.softWrap, isFalse);
      expect(rendered.overflow, TextOverflow.ellipsis);
      expect(rendered.maxLines, 2);
      expect(rendered.textWidthBasis, TextWidthBasis.longestLine);
      expect(rendered.textHeightBehavior, heightBehavior);
      final style = rendered.text.style!;
      expect(
        style.foreground?.color ?? style.color,
        theme.colorScheme.onSurfaceVariant,
      );
    });

    for (final brightness in Brightness.values) {
      testWidgets('meets text contrast in ${brightness.name} theme', (
        tester,
      ) async {
        await _expectTextContrast(
          tester,
          MaterialApp(
            theme: ThemeData(brightness: brightness),
            home: const Scaffold(body: NotAvailableText(label: Text('N/A'))),
          ),
        );
      });
    }

    testWidgets('recolours ambient stroke paint and meets text contrast', (
      tester,
    ) async {
      final theme = ThemeData();
      final shader = LinearGradient(
        colors: [
          theme.colorScheme.surfaceContainerHighest,
          theme.colorScheme.surface,
        ],
      ).createShader(const Rect.fromLTWH(0, 0, 100, 20));
      final foreground = Paint()
        ..shader = shader
        ..color = theme.colorScheme.surfaceContainerHighest
        ..colorFilter = const ColorFilter.mode(
          Color(0xFFFF0000),
          BlendMode.srcIn,
        )
        ..invertColors = true
        ..blendMode = BlendMode.dst
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3;
      final tree = MaterialApp(
        theme: theme,
        home: Scaffold(
          body: DefaultTextStyle(
            style: TextStyle(foreground: foreground),
            child: const NotAvailableText(label: Text('N/A')),
          ),
        ),
      );
      await tester.pumpWidget(tree);

      final style = _renderedStyle(tester, find.text('N/A'));
      expect(
        style.foreground?.color ?? style.color,
        isSameColorAs(theme.colorScheme.onSurfaceVariant),
      );
      expect(style.foreground?.shader, isNull);
      expect(style.foreground?.colorFilter, isNull);
      expect(style.foreground?.invertColors, isFalse);
      expect(style.foreground?.blendMode, BlendMode.srcOver);
      expect(style.foreground?.style, PaintingStyle.stroke);
      expect(style.foreground?.strokeWidth, 3);
      expect(
        foreground.color,
        isSameColorAs(theme.colorScheme.surfaceContainerHighest),
      );
      expect(foreground.shader, same(shader));
      await _expectTextContrast(tester, tree);
    });

    testWidgets('does not animate when the ambient paint is unchanged', (
      tester,
    ) async {
      final foreground = Paint()..color = const Color(0xFFFFFFFF);
      Widget buildTree(String label) => MaterialApp(
        home: Scaffold(
          body: DefaultTextStyle(
            style: TextStyle(foreground: foreground),
            child: NotAvailableText(label: Text(label)),
          ),
        ),
      );

      await tester.pumpWidget(buildTree('N/A'));
      await tester.pumpAndSettle();
      await tester.pumpWidget(buildTree('N/A'));

      expect(tester.hasRunningAnimations, isFalse);
    });

    testWidgets('falls back to the theme body style outside Material', (
      tester,
    ) async {
      late ThemeData theme;
      await tester.pumpWidget(
        Theme(
          data: ThemeData(fontFamily: _themeFont),
          child: Directionality(
            textDirection: TextDirection.ltr,
            child: Builder(
              builder: (context) {
                theme = Theme.of(context);
                return const NotAvailableText(label: Text('N/A'));
              },
            ),
          ),
        ),
      );

      final actual = _renderedStyle(tester, find.text('N/A'));
      expect(actual.fontFamily, _themeFont);
      expect(actual.fontSize, theme.textTheme.bodyMedium!.fontSize);
      expect(actual.fontSize, isNotNull);
      expect(actual.color, theme.colorScheme.onSurfaceVariant);
    });
  });
}
