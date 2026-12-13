package br.dev.odevfigueiredo.survivalserver;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;

final class ClientViews {
    static final int BACKGROUND = Color.rgb(16, 17, 23);
    static final int SURFACE = Color.rgb(25, 27, 36);
    static final int BORDER = Color.rgb(56, 53, 66);
    static final int TEXT = Color.rgb(248, 241, 245);
    static final int MUTED = Color.rgb(192, 185, 200);
    static final int ERROR = Color.rgb(255, 130, 153);
    static final int MINT = Color.rgb(137, 226, 185);

    private final Context context;
    final int ruby;
    final int onRuby;

    ClientViews(Context context) {
        this.context = context;
        ruby = context.getColor(R.color.ruby);
        onRuby = context.getColor(R.color.on_ruby);
    }

    int dp(float number) {
        return Math.round(context.getResources().getDisplayMetrics().density * number);
    }

    TextView label(String value, float size, int color, boolean strong) {
        TextView label = new TextView(context);
        label.setText(value);
        label.setTextSize(size);
        label.setTextColor(color);
        if (strong) label.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        label.setLineSpacing(dp(2), 1f);
        return label;
    }

    GradientDrawable background(int fill, int border, float radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(fill);
        shape.setCornerRadius(dp(radius));
        if (border != Color.TRANSPARENT) shape.setStroke(dp(1), border);
        return shape;
    }

    TextView button(String text, boolean primary, Runnable action) {
        TextView view = label(text, 15, primary ? onRuby : TEXT, true);
        view.setMinimumHeight(dp(52));
        view.setGravity(Gravity.CENTER);
        view.setPadding(dp(14), dp(7), dp(14), dp(7));
        view.setFocusable(true);
        view.setBackground(new RippleDrawable(ColorStateList.valueOf(0x29FFFFFF),
                background(primary ? ruby : SURFACE, primary ? 0x80FAF3EA : BORDER, 13), null));
        view.setOnClickListener(v -> action.run());
        return view;
    }

    TextView icon(String icon, String contentDescription, Runnable action) {
        TextView button = label(icon, 24, TEXT, false);
        button.setContentDescription(contentDescription);
        button.setGravity(Gravity.CENTER);
        button.setMinWidth(dp(48));
        button.setMinHeight(dp(48));
        button.setFocusable(true);
        button.setBackground(new RippleDrawable(ColorStateList.valueOf(0x29FFFFFF), null,
                background(Color.WHITE, Color.TRANSPARENT, 12)));
        button.setOnClickListener(v -> action.run());
        return button;
    }

    LinearLayout column() {
        LinearLayout layout = new LinearLayout(context);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    LinearLayout row() {
        LinearLayout layout = new LinearLayout(context);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        return layout;
    }

    void add(LinearLayout parent, android.view.View child, int top) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(top);
        parent.addView(child, params);
    }
}
