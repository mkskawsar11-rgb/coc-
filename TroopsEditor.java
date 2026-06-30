import javax.swing.*;
import javax.swing.border.*;
import javax.swing.plaf.basic.*;
import javax.swing.text.*;
import java.awt.*;
import java.awt.event.*;
import java.awt.geom.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import org.json.simple.*;
import org.json.simple.parser.*;

/**
 * Troops Config Editor — Java Swing edition
 * Converted from Python/CustomTkinter by Claude.
 *
 * Dependencies: json-simple-1.1.1.jar  (drop into same folder)
 * Compile : javac -cp ".;json-simple-1.1.1.jar" TroopsEditor.java
 * Run     : java  -cp ".;json-simple-1.1.1.jar" TroopsEditor
 *           (Linux/Mac: use : instead of ; in -cp)
 */
public class TroopsEditor extends JFrame {

    // ── Colour palette ────────────────────────────────────────────────────────
    static final Color BG      = hex("#0d0f14");
    static final Color SURF    = hex("#13161e");
    static final Color SURF2   = hex("#1a1e2a");
    static final Color BORDER  = hex("#252a38");
    static final Color GOLD    = hex("#f5c842");
    static final Color ELIXIR  = hex("#b85ef7");
    static final Color TEAL    = hex("#3ad6a4");
    static final Color ACCENT  = hex("#4f8ef7");
    static final Color TEXT    = hex("#e8eaf0");
    static final Color MUTED   = hex("#6b7594");
    static final Color DANGER  = hex("#f75a5a");
    static final Color SUCCESS = hex("#3ad67a");
    static final Color ORANGE  = hex("#f5a623");

    static Color hex(String h) { return Color.decode(h); }

    // ── Hero definitions ──────────────────────────────────────────────────────
    static final String[][] HEROES = {
        {"king",         "👑", "Barbarian King"},
        {"queen",        "🏹", "Archer Queen"},
        {"warden",       "📖", "Grand Warden"},
        {"champion",     "🛡", "Royal Champion"},
        {"minion_prince","👿", "Minion Prince"},
        {"dragon_duke",  "🐉", "Dragon Duke"},
    };
    static final String[][] SPELLS = {
        {"clone", "🔮", "Clone"},
        {"rage",  "🔴", "Rage"},
        {"freeze","❄",  "Freeze"},
        {"totem", "🗿", "Totem"},
        {"jump",  "🟢", "Jump"},
    };

    // ── File paths ─────────────────────────────────────────────────────────────
    final String scriptDir;
    final String jsonFile;
    final String ccFile;

    // ── Widget references ──────────────────────────────────────────────────────
    TroopRow[]   troopRows  = new TroopRow[10];
    HeroRow[]    heroRows   = new HeroRow[HEROES.length];
    SpellRow[]   spellRows  = new SpellRow[SPELLS.length];

    JLabel       statusLabel;
    JTextArea    jsonPreview;
    JTextArea    logBox;
    JButton      startBtn, stopBtn;
    JLabel       ledLabel, ledText;
    JLabel       activeBadge;
    JButton      btnTap, btnHold, btnDrag;
    JLabel       amodeDesc;
    String       attackMode = "tap";
    Process      botProcess;

    // ══════════════════════════════════════════════════════════════════════════
    // ENTRY POINT
    // ══════════════════════════════════════════════════════════════════════════
    public static void main(String[] args) {
        // Force dark title-bar on Windows 11 and smooth rendering
        System.setProperty("sun.java2d.opengl", "true");
        try { UIManager.setLookAndFeel(UIManager.getSystemLookAndFeelClassName()); }
        catch (Exception ignored) {}
        SwingUtilities.invokeLater(() -> new TroopsEditor().setVisible(true));
    }

    // ══════════════════════════════════════════════════════════════════════════
    // CONSTRUCTOR
    // ══════════════════════════════════════════════════════════════════════════
    public TroopsEditor() {
        scriptDir = Paths.get("").toAbsolutePath().toString();
        jsonFile  = scriptDir + File.separator + "troops.json";
        ccFile    = scriptDir + File.separator + "cc.py";

        setTitle("Troops Config Editor");
        setDefaultCloseOperation(DO_NOTHING_ON_CLOSE);
        setMinimumSize(new Dimension(500, 720));
        setSize(540, 860);
        setBackground(BG);
        getContentPane().setBackground(BG);
        setLayout(new BorderLayout());

        addWindowListener(new WindowAdapter() {
            public void windowClosing(WindowEvent e) { onClose(); }
        });

        // Globally override UI colours for sliders / scroll bars
        patchUIDefaults();

        JTabbedPane tabs = buildTabs();
        add(tabs, BorderLayout.CENTER);
        add(buildBottomBar(), BorderLayout.SOUTH);

        loadJson();
        setLocationRelativeTo(null);
    }

    void onClose() {
        if (botProcess != null) botProcess.destroyForcibly();
        dispose();
    }

    // ══════════════════════════════════════════════════════════════════════════
    // TABS
    // ══════════════════════════════════════════════════════════════════════════
    JTabbedPane buildTabs() {
        JTabbedPane tabs = new JTabbedPane();
        tabs.setBackground(BG);
        tabs.setForeground(TEXT);
        tabs.setFont(font(12, true));
        tabs.setOpaque(true);
        styleTabs(tabs);

        tabs.addTab("⚙ Config", buildConfigTab());
        tabs.addTab("📋 Logs",  buildLogsTab());
        return tabs;
    }

    void styleTabs(JTabbedPane tp) {
        tp.setUI(new BasicTabbedPaneUI() {
            protected void installDefaults() {
                super.installDefaults();
                highlight = SURF;
                lightHighlight = BORDER;
                shadow = BG;
                darkShadow = BG;
                focus = ACCENT;
            }
            protected void paintTabBackground(Graphics g, int tabPlacement,
                    int tabIndex, int x, int y, int w, int h, boolean isSelected) {
                g.setColor(isSelected ? ACCENT : SURF);
                g.fillRoundRect(x+1, y+1, w-2, h-2, 8, 8);
            }
            protected void paintTabBorder(Graphics g, int tp2, int idx,
                    int x, int y, int w, int h, boolean sel) {}
            protected void paintFocusIndicator(Graphics g, int tp2,
                    Rectangle[] rects, int idx, Rectangle iconRect,
                    Rectangle textRect, boolean isSelected) {}
            protected int getTabLabelShiftY(int tabPlacement, int tabIndex, boolean isSelected) { return 0; }
        });
    }

    // ══════════════════════════════════════════════════════════════════════════
    // CONFIG TAB
    // ══════════════════════════════════════════════════════════════════════════
    JScrollPane buildConfigTab() {
        JPanel p = new JPanel();
        p.setLayout(new BoxLayout(p, BoxLayout.Y_AXIS));
        p.setBackground(BG);
        p.setBorder(new EmptyBorder(0, 0, 20, 0));

        // ── Header ────────────────────────────────────────────────────────────
        p.add(vgap(14));
        JPanel hdr = card(p);
        hdr.setLayout(new BorderLayout(10, 0));
        hdr.setBorder(new EmptyBorder(10, 12, 10, 12));
        JPanel icoWrap = roundPanel(DANGER, 38, 38, 8);
        icoWrap.add(label("⚔", 16, TEXT, false));
        hdr.add(icoWrap, BorderLayout.WEST);
        JPanel titWrap = new JPanel(new GridLayout(2,1));
        titWrap.setBackground(SURF);
        titWrap.add(label("Troops Config", 14, TEXT, true));
        titWrap.add(label(jsonFile, 9, MUTED, false));
        hdr.add(titWrap, BorderLayout.CENTER);
        statusLabel = label("● Loading", 11, SUCCESS, true);
        hdr.add(statusLabel, BorderLayout.EAST);

        // ── Attack mode ───────────────────────────────────────────────────────
        p.add(vgap(12));
        sectionHeader(p, "⚡", ACCENT, "ATTACK MODE");
        JPanel mc = card(p);
        mc.setLayout(new BoxLayout(mc, BoxLayout.Y_AXIS));
        mc.add(vgap(8));
        JPanel br = hRow(mc, 10, 4);
        btnTap  = modeBtn("👆 TAP");
        btnHold = modeBtn("✊ HOLD");
        btnDrag = modeBtn("🫳 DRAG");
        styleActiveMode(btnTap, true);
        styleActiveMode(btnHold, false);
        styleActiveMode(btnDrag, false);
        btnTap.addActionListener(e -> setAttackMode("tap"));
        btnHold.addActionListener(e -> setAttackMode("hold"));
        btnDrag.addActionListener(e -> setAttackMode("drag"));
        br.add(btnTap); br.add(Box.createHorizontalStrut(6));
        br.add(btnHold); br.add(Box.createHorizontalStrut(6));
        br.add(btnDrag);
        amodeDesc = label("Burst tap to deploy troops one by one.", 10, MUTED, false);
        amodeDesc.setBorder(new EmptyBorder(4, 10, 8, 10));
        amodeDesc.setAlignmentX(0f);
        mc.add(amodeDesc);

        // ── Troops ────────────────────────────────────────────────────────────
        p.add(vgap(12));
        JPanel secTroops = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
        secTroops.setBackground(BG);
        secTroops.setBorder(new EmptyBorder(0, 16, 3, 16));
        secTroops.setMaximumSize(new Dimension(Integer.MAX_VALUE, 30));
        secTroops.setAlignmentX(0f);
        secTroops.add(label("🪖  TROOPS", 10, MUTED, true));
        activeBadge = label("2 active", 9, ACCENT, true);
        activeBadge.setOpaque(true);
        activeBadge.setBackground(hex("#16243d"));
        activeBadge.setBorder(new EmptyBorder(2, 8, 2, 8));
        secTroops.add(Box.createHorizontalStrut(8));
        secTroops.add(activeBadge);
        p.add(secTroops);

        JPanel tc = card(p);
        tc.setLayout(new BoxLayout(tc, BoxLayout.Y_AXIS));
        tc.add(vgap(6));
        for (int i = 0; i < 10; i++) {
            troopRows[i] = new TroopRow(i+1, 0, true, this::onTroopChange);
            tc.add(troopRows[i]);
            tc.add(vgap(3));
        }
        tc.add(vgap(6));

        // ── Heroes ────────────────────────────────────────────────────────────
        p.add(vgap(12));
        sectionHeader(p, "👑", GOLD, "HEROES — ABILITY DELAY");
        JPanel hc = card(p);
        hc.setLayout(new BoxLayout(hc, BoxLayout.Y_AXIS));
        hc.add(vgap(6));
        for (int i = 0; i < HEROES.length; i++) {
            heroRows[i] = new HeroRow(HEROES[i][1], HEROES[i][2], 20, this::onChange);
            hc.add(heroRows[i]);
            hc.add(vgap(3));
        }
        hc.add(vgap(6));

        // ── Spells ────────────────────────────────────────────────────────────
        p.add(vgap(12));
        sectionHeader(p, "✨", ELIXIR, "SPELLS");
        JPanel spc = card(p);
        spc.setLayout(new BoxLayout(spc, BoxLayout.Y_AXIS));
        spc.add(vgap(6));
        for (int i = 0; i < SPELLS.length; i++) {
            spellRows[i] = new SpellRow(SPELLS[i][1], SPELLS[i][2], 0, 15, this::onChange);
            spc.add(spellRows[i]);
            spc.add(vgap(3));
        }
        spc.add(vgap(6));

        // ── JSON preview ──────────────────────────────────────────────────────
        p.add(vgap(12));
        sectionHeader(p, "📄", TEAL, "JSON PREVIEW");
        JPanel jc = card(p);
        jsonPreview = new JTextArea(10, 40);
        jsonPreview.setFont(new Font("Consolas", Font.PLAIN, 11));
        jsonPreview.setBackground(BG);
        jsonPreview.setForeground(hex("#8fa3cc"));
        jsonPreview.setCaretColor(hex("#8fa3cc"));
        jsonPreview.setEditable(false);
        jsonPreview.setBorder(new EmptyBorder(8, 8, 8, 8));
        JScrollPane jScroll = new JScrollPane(jsonPreview);
        jScroll.setBorder(BorderFactory.createEmptyBorder());
        jScroll.setBackground(BG);
        jScroll.getVerticalScrollBar().setBackground(SURF2);
        jc.setLayout(new BorderLayout());
        jc.add(jScroll);
        jc.setPreferredSize(new Dimension(480, 200));
        jc.setMaximumSize(new Dimension(Integer.MAX_VALUE, 200));

        // ── Action buttons ────────────────────────────────────────────────────
        p.add(vgap(10));
        JPanel bf = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
        bf.setBackground(BG);
        bf.setBorder(new EmptyBorder(0, 14, 0, 14));
        bf.setMaximumSize(new Dimension(Integer.MAX_VALUE, 48));
        bf.setAlignmentX(0f);
        JButton reloadBtn = actionBtn("🔄 Reload", SURF2, TEXT);
        reloadBtn.addActionListener(e -> loadJson());
        JButton saveBtn = actionBtn("💾 Save to File", ACCENT, TEXT);
        saveBtn.addActionListener(e -> saveJson());
        bf.add(reloadBtn);
        bf.add(Box.createHorizontalStrut(8));
        bf.add(saveBtn);
        p.add(bf);

        JScrollPane scroll = new JScrollPane(p);
        scroll.setBackground(BG);
        scroll.getViewport().setBackground(BG);
        scroll.setBorder(BorderFactory.createEmptyBorder());
        scroll.getVerticalScrollBar().setUnitIncrement(16);
        scroll.setHorizontalScrollBarPolicy(JScrollPane.HORIZONTAL_SCROLLBAR_NEVER);
        styleScrollBar(scroll.getVerticalScrollBar());
        return scroll;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // LOGS TAB
    // ══════════════════════════════════════════════════════════════════════════
    JPanel buildLogsTab() {
        JPanel p = new JPanel(new BorderLayout(0, 6));
        p.setBackground(BG);
        p.setBorder(new EmptyBorder(12, 12, 12, 12));

        JPanel top = new JPanel(new BorderLayout());
        top.setBackground(BG);
        top.add(label("📋  Live Logs", 14, TEXT, true), BorderLayout.WEST);
        JButton clearBtn = actionBtn("🗑 Clear", SURF2, MUTED);
        clearBtn.addActionListener(e -> clearLogs());
        top.add(clearBtn, BorderLayout.EAST);
        p.add(top, BorderLayout.NORTH);

        logBox = new JTextArea();
        logBox.setFont(new Font("Consolas", Font.PLAIN, 11));
        logBox.setBackground(BG);
        logBox.setForeground(TEXT);
        logBox.setCaretColor(TEXT);
        logBox.setEditable(false);
        logBox.setBorder(new EmptyBorder(8, 8, 8, 8));
        JScrollPane ls = new JScrollPane(logBox);
        ls.setBorder(BorderFactory.createLineBorder(BORDER));
        styleScrollBar(ls.getVerticalScrollBar());
        p.add(ls, BorderLayout.CENTER);
        return p;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // BOTTOM BAR
    // ══════════════════════════════════════════════════════════════════════════
    JPanel buildBottomBar() {
        JPanel bar = new JPanel(new BorderLayout(14, 0));
        bar.setBackground(SURF);
        bar.setBorder(new CompoundBorder(
            new MatteBorder(1, 0, 0, 0, BORDER),
            new EmptyBorder(10, 14, 10, 14)
        ));
        bar.setPreferredSize(new Dimension(0, 64));

        // LED
        JPanel ledBox = new JPanel(new GridLayout(2, 1, 0, 0));
        ledBox.setBackground(SURF);
        ledLabel = label("●", 20, DANGER, false);
        ledText  = label("Stopped", 9, MUTED, true);
        ledBox.add(ledLabel);
        ledBox.add(ledText);
        bar.add(ledBox, BorderLayout.WEST);

        // Start / Stop
        JPanel btnBox = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 0));
        btnBox.setBackground(SURF);
        startBtn = bigBtn("▶  Start", SUCCESS, hex("#06210f"));
        stopBtn  = bigBtn("⏹  Stop",  DANGER,  hex("#220505"));
        stopBtn.setEnabled(false);
        startBtn.addActionListener(e -> startBot());
        stopBtn.addActionListener(e  -> stopBot());
        btnBox.add(startBtn);
        btnBox.add(stopBtn);
        bar.add(btnBox, BorderLayout.CENTER);

        bar.add(label("cc.py", 10, MUTED, false), BorderLayout.EAST);
        return bar;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // ATTACK MODE
    // ══════════════════════════════════════════════════════════════════════════
    void setAttackMode(String m) {
        attackMode = m;
        styleActiveMode(btnTap,  m.equals("tap"));
        styleActiveMode(btnHold, m.equals("hold"));
        styleActiveMode(btnDrag, m.equals("drag"));
        String desc = switch (m) {
            case "hold" -> "Hold-point deploy — holds on a position to deploy.";
            case "drag" -> "Drag and drop deploy across the battlefield.";
            default     -> "Burst tap to deploy troops one by one.";
        };
        amodeDesc.setText(desc);
        onChange();
    }

    void styleActiveMode(JButton btn, boolean active) {
        btn.setBackground(active ? ACCENT : SURF2);
        btn.setForeground(TEXT);
        btn.repaint();
    }

    // ══════════════════════════════════════════════════════════════════════════
    // JSON BUILD / LOAD / SAVE
    // ══════════════════════════════════════════════════════════════════════════
    @SuppressWarnings("unchecked")
    JSONObject buildJson() {
        JSONObject root = new JSONObject();
        root.put("attack_mode", attackMode);
        root.put("_attack_mode_options",
                 "tap = burst tap deploy | hold = hold-point deploy | drag = drag and drop deploy");

        JSONObject troops = new JSONObject();
        for (int i = 0; i < 10; i++) {
            JSONObject t = new JSONObject();
            t.put("count",   (long) troopRows[i].getCount());
            t.put("enabled", troopRows[i].isEnabled2());
            troops.put("troop_" + (i+1), t);
        }
        root.put("troops", troops);

        JSONObject heroes = new JSONObject();
        for (int i = 0; i < HEROES.length; i++) {
            JSONObject h = new JSONObject();
            h.put("ability_delay", (long) heroRows[i].getDelay());
            heroes.put(HEROES[i][0], h);
        }
        root.put("heroes", heroes);

        JSONObject spells = new JSONObject();
        for (int i = 0; i < SPELLS.length; i++) {
            JSONObject s = new JSONObject();
            s.put("count",        (long) spellRows[i].getCount());
            s.put("deploy_delay", (long) spellRows[i].getDelay());
            spells.put(SPELLS[i][0], s);
        }
        root.put("spells", spells);
        return root;
    }

    void onChange() {
        String txt = prettyJson(buildJson());
        jsonPreview.setText(txt);
        jsonPreview.setCaretPosition(0);
    }

    void onTroopChange() {
        long active = Arrays.stream(troopRows)
                            .filter(r -> r.isEnabled2() && r.getCount() > 0).count();
        activeBadge.setText(active + " active");
        onChange();
    }

    void loadJson() {
        try {
            JSONParser parser = new JSONParser();
            JSONObject d = (JSONObject) parser.parse(new FileReader(jsonFile));

            String am = (String) d.getOrDefault("attack_mode", "tap");
            setAttackMode(am);
            btnTap.repaint(); btnHold.repaint(); btnDrag.repaint();

            JSONObject troops = (JSONObject) d.getOrDefault("troops", new JSONObject());
            for (int i = 0; i < 10; i++) {
                JSONObject t = (JSONObject) troops.getOrDefault("troop_"+(i+1), new JSONObject());
                int cnt = toInt(t.getOrDefault("count", 0L));
                boolean en = toBool(t.getOrDefault("enabled", Boolean.TRUE));
                troopRows[i].setVal(cnt, en);
            }
            onTroopChange();

            JSONObject heroes = (JSONObject) d.getOrDefault("heroes", new JSONObject());
            for (int i = 0; i < HEROES.length; i++) {
                JSONObject h = (JSONObject) heroes.getOrDefault(HEROES[i][0], new JSONObject());
                heroRows[i].setVal(toInt(h.getOrDefault("ability_delay", 20L)));
            }

            JSONObject spells = (JSONObject) d.getOrDefault("spells", new JSONObject());
            for (int i = 0; i < SPELLS.length; i++) {
                JSONObject s = (JSONObject) spells.getOrDefault(SPELLS[i][0], new JSONObject());
                spellRows[i].setVal(toInt(s.getOrDefault("count", 0L)),
                                    toInt(s.getOrDefault("deploy_delay", 15L)));
            }

            setStatus("● Loaded", SUCCESS);
            onChange();
        } catch (FileNotFoundException ex) {
            setStatus("⚠ File not found", DANGER);
        } catch (Exception ex) {
            setStatus("⚠ " + ex.getMessage(), DANGER);
        }
    }

    void saveJson() {
        try (FileWriter fw = new FileWriter(jsonFile)) {
            fw.write(prettyJson(buildJson()));
            setStatus("✓ Saved", SUCCESS);
            Timer t = new Timer(2000, e -> setStatus("● Ready", SUCCESS));
            t.setRepeats(false); t.start();
        } catch (Exception ex) {
            setStatus("⚠ " + ex.getMessage(), DANGER);
        }
    }

    void setStatus(String text, Color c) {
        statusLabel.setText(text);
        statusLabel.setForeground(c);
    }

    // ══════════════════════════════════════════════════════════════════════════
    // BOT PROCESS
    // ══════════════════════════════════════════════════════════════════════════
    void startBot() {
        if (botProcess != null && botProcess.isAlive()) return;
        if (!new File(ccFile).exists()) {
            appendLog("⚠ cc.py not found in folder.", DANGER);
            return;
        }
        try {
            clearLogs();
            appendLog("▶ Starting cc.py ...", SUCCESS);
            ProcessBuilder pb = new ProcessBuilder("python", "-u", ccFile);
            pb.directory(new File(scriptDir));
            pb.redirectErrorStream(true);
            Map<String, String> env = pb.environment();
            env.put("PYTHONIOENCODING", "utf-8");
            botProcess = pb.start();
            ledLabel.setForeground(SUCCESS);
            ledText.setText("Running"); ledText.setForeground(SUCCESS);
            startBtn.setEnabled(false); stopBtn.setEnabled(true);
            streamLogs();
            watchProcess();
        } catch (Exception ex) {
            appendLog("⚠ Failed to start: " + ex.getMessage(), DANGER);
        }
    }

    void streamLogs() {
        new Thread(() -> {
            try (BufferedReader br = new BufferedReader(
                    new InputStreamReader(botProcess.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    final String l = line;
                    Color c = null;
                    String low = l.toLowerCase();
                    if (low.contains("error") || low.contains("fail")) c = DANGER;
                    else if (low.contains("warn")) c = GOLD;
                    else if (low.contains("[attack]") || low.contains("[info]")) c = ACCENT;
                    final Color fc = c;
                    SwingUtilities.invokeLater(() -> appendLog(l, fc));
                }
            } catch (Exception ignored) {}
        }, "log-reader").start();
    }

    void watchProcess() {
        new Thread(() -> {
            try { botProcess.waitFor(); } catch (Exception ignored) {}
            SwingUtilities.invokeLater(this::onProcessEnded);
        }, "proc-watcher").start();
    }

    void onProcessEnded() {
        ledLabel.setForeground(DANGER);
        ledText.setText("Stopped"); ledText.setForeground(MUTED);
        startBtn.setEnabled(true); stopBtn.setEnabled(false);
        appendLog("⏹ cc.py has stopped.", MUTED);
        botProcess = null;
    }

    void stopBot() {
        if (botProcess != null) botProcess.destroyForcibly();
        ledLabel.setForeground(DANGER);
        ledText.setText("Stopped"); ledText.setForeground(MUTED);
        startBtn.setEnabled(true); stopBtn.setEnabled(false);
        appendLog("⏹ Stopped by user.", MUTED);
        botProcess = null;
    }

    void appendLog(String text, Color c) {
        logBox.append(text + "\n");
        if (c != null) {
            // Simple coloured append via StyledDocument is only possible with
            // JTextPane; for simplicity we just append plain — colour coding
            // is a nice-to-have. Upgrade to JTextPane later if desired.
        }
        logBox.setCaretPosition(logBox.getDocument().getLength());
    }

    void clearLogs() { logBox.setText(""); }

    // ══════════════════════════════════════════════════════════════════════════
    // UI HELPERS
    // ══════════════════════════════════════════════════════════════════════════
    JLabel label(String txt, int sz, Color fg, boolean bold) {
        JLabel l = new JLabel(txt);
        l.setFont(font(sz, bold));
        l.setForeground(fg);
        return l;
    }

    Font font(int sz, boolean bold) {
        return new Font("Segoe UI", bold ? Font.BOLD : Font.PLAIN, sz);
    }

    /** Adds a titled section divider to a BoxLayout panel */
    void sectionHeader(JPanel parent, String icon, Color iconColor, String text) {
        JPanel f = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
        f.setBackground(BG);
        f.setBorder(new EmptyBorder(0, 16, 3, 16));
        f.setMaximumSize(new Dimension(Integer.MAX_VALUE, 28));
        f.setAlignmentX(0f);
        JLabel ic = label(icon, 12, iconColor, false);
        JLabel tx = label("  " + text, 10, MUTED, true);
        f.add(ic); f.add(tx);
        parent.add(f);
    }

    /** Creates a dark card panel and adds it to the parent. Returns the card. */
    JPanel card(JPanel parent) {
        JPanel c = new JPanel();
        c.setBackground(SURF);
        c.setBorder(new CompoundBorder(
            new EmptyBorder(0, 14, 0, 14),
            new CompoundBorder(
                new LineBorder(BORDER, 1, true),
                new EmptyBorder(0, 0, 0, 0)
            )
        ));
        c.setAlignmentX(0f);
        c.setMaximumSize(new Dimension(Integer.MAX_VALUE, Integer.MAX_VALUE));
        parent.add(c);
        return c;
    }

    /** Horizontal row with left-padding added to a BoxLayout panel */
    JPanel hRow(JPanel parent, int padX, int padY) {
        JPanel r = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, padY));
        r.setBackground(SURF);
        r.setBorder(new EmptyBorder(0, padX, 0, padX));
        r.setAlignmentX(0f);
        r.setMaximumSize(new Dimension(Integer.MAX_VALUE, 52));
        parent.add(r);
        return r;
    }

    JButton modeBtn(String text) {
        JButton b = new JButton(text);
        b.setFont(font(11, true));
        b.setPreferredSize(new Dimension(90, 34));
        b.setBorderPainted(false);
        b.setFocusPainted(false);
        b.setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        return b;
    }

    JButton actionBtn(String text, Color bg, Color fg) {
        JButton b = new JButton(text);
        b.setFont(font(13, true));
        b.setBackground(bg);
        b.setForeground(fg);
        b.setBorderPainted(false);
        b.setFocusPainted(false);
        b.setOpaque(true);
        b.setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        b.setBorder(new EmptyBorder(6, 14, 6, 14));
        return b;
    }

    JButton bigBtn(String text, Color bg, Color fg) {
        JButton b = actionBtn(text, bg, fg);
        b.setFont(font(14, true));
        b.setPreferredSize(new Dimension(120, 42));
        return b;
    }

    JPanel roundPanel(Color bg, int w, int h, int arc) {
        JPanel p = new JPanel(new GridBagLayout()) {
            protected void paintComponent(Graphics g) {
                Graphics2D g2 = (Graphics2D) g.create();
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g2.setColor(bg);
                g2.fill(new RoundRectangle2D.Float(0, 0, w, h, arc, arc));
                g2.dispose();
            }
        };
        p.setOpaque(false);
        p.setPreferredSize(new Dimension(w, h));
        p.setMinimumSize(new Dimension(w, h));
        p.setMaximumSize(new Dimension(w, h));
        return p;
    }

    Component vgap(int h) { return Box.createVerticalStrut(h); }

    void styleScrollBar(JScrollBar sb) {
        sb.setBackground(BG);
        sb.setForeground(BORDER);
        sb.setUI(new BasicScrollBarUI() {
            protected void configureScrollBarColors() {
                thumbColor = BORDER;
                trackColor = SURF;
            }
            protected JButton createDecreaseButton(int o) { return zeroBtn(); }
            protected JButton createIncreaseButton(int o) { return zeroBtn(); }
            JButton zeroBtn() {
                JButton b = new JButton(); b.setPreferredSize(new Dimension(0,0)); return b;
            }
        });
    }

    void patchUIDefaults() {
        UIManager.put("Slider.background",        BG);
        UIManager.put("Slider.foreground",        ACCENT);
        UIManager.put("Slider.focus",             BG);
        UIManager.put("Slider.trackColor",        BORDER);
        UIManager.put("Panel.background",         BG);
        UIManager.put("ScrollPane.background",    BG);
        UIManager.put("Viewport.background",      BG);
        UIManager.put("TabbedPane.background",    BG);
        UIManager.put("TabbedPane.foreground",    TEXT);
        UIManager.put("TabbedPane.selected",      ACCENT);
        UIManager.put("TabbedPane.contentAreaColor", BG);
        UIManager.put("TabbedPane.tabAreaBackground", SURF);
    }

    // ══════════════════════════════════════════════════════════════════════════
    // JSON PRETTY PRINTER (no external lib needed)
    // ══════════════════════════════════════════════════════════════════════════
    static String prettyJson(JSONObject obj) {
        String raw = obj.toJSONString();
        StringBuilder sb = new StringBuilder();
        int indent = 0;
        boolean inString = false;
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '"' && (i == 0 || raw.charAt(i-1) != '\\')) inString = !inString;
            if (inString) { sb.append(c); continue; }
            switch (c) {
                case '{': case '[' -> { sb.append(c).append('\n').append("  ".repeat(++indent)); }
                case '}': case ']' -> { sb.append('\n').append("  ".repeat(--indent)).append(c); }
                case ','           -> { sb.append(c).append('\n').append("  ".repeat(indent)); }
                case ':'           -> sb.append(": ");
                default            -> sb.append(c);
            }
        }
        return sb.toString();
    }

    static int  toInt(Object o)  { return o instanceof Long l ? l.intValue() : 0; }
    static boolean toBool(Object o) {
        if (o instanceof Boolean b) return b;
        if (o instanceof String s)  return s.equalsIgnoreCase("true");
        return true;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // INNER WIDGET: TroopRow
    // ══════════════════════════════════════════════════════════════════════════
    class TroopRow extends JPanel {
        private final JSlider  slider;
        private final JTextField field;
        private final JToggleButton toggle;
        private final Runnable cb;
        private boolean updating;

        TroopRow(int idx, int defCount, boolean defOn, Runnable cb) {
            this.cb = cb;
            setBackground(SURF2);
            setBorder(new CompoundBorder(
                new MatteBorder(1, 1, 1, 1, BORDER),
                new EmptyBorder(6, 10, 6, 10)
            ));
            setLayout(new BoxLayout(this, BoxLayout.X_AXIS));
            setMaximumSize(new Dimension(Integer.MAX_VALUE, 38));
            setAlignmentX(0f);

            add(fixedLabel(String.valueOf(idx), 11, MUTED, false, 20));
            add(Box.createHorizontalStrut(4));
            add(fixedLabel("Troop " + idx, 12, TEXT, true, 70));
            add(Box.createHorizontalStrut(4));

            slider = darkSlider(0, 40, defCount, ACCENT);
            add(slider);
            add(Box.createHorizontalStrut(8));

            field = numField(defCount, 50);
            add(field);
            add(Box.createHorizontalStrut(8));

            toggle = buildToggle(defOn);
            add(toggle);

            applyEnabledStyle(defOn);

            slider.addChangeListener(e -> {
                if (updating) return;
                updating = true;
                field.setText(String.valueOf(slider.getValue()));
                updating = false;
                cb.run();
            });
            field.getDocument().addDocumentListener(new DocListener(() -> {
                if (updating) return;
                try {
                    int v = Math.max(0, Math.min(40, Integer.parseInt(field.getText())));
                    updating = true; slider.setValue(v); updating = false;
                    cb.run();
                } catch (NumberFormatException ignored) {}
            }));
            toggle.addActionListener(e -> {
                applyEnabledStyle(toggle.isSelected());
                cb.run();
            });
        }

        void applyEnabledStyle(boolean on) {
            slider.setEnabled(on);
            field.setEnabled(on);
            field.setBackground(on ? BG : SURF2);
        }

        int  getCount()    { try { return Integer.parseInt(field.getText()); } catch (Exception e) { return 0; } }
        boolean isEnabled2() { return toggle.isSelected(); }
        void setVal(int count, boolean on) {
            updating = true;
            slider.setValue(count); field.setText(String.valueOf(count)); toggle.setSelected(on);
            applyEnabledStyle(on);
            updating = false;
        }
    }

    // ══════════════════════════════════════════════════════════════════════════
    // INNER WIDGET: HeroRow
    // ══════════════════════════════════════════════════════════════════════════
    class HeroRow extends JPanel {
        private final JSlider    slider;
        private final JTextField field;
        private final JLabel     secLabel;
        private final Runnable   cb;
        private boolean updating;

        HeroRow(String icon, String lbl, int defDelay, Runnable cb) {
            this.cb = cb;
            setBackground(SURF2);
            setBorder(new CompoundBorder(
                new MatteBorder(1, 1, 1, 1, BORDER),
                new EmptyBorder(6, 10, 6, 10)
            ));
            setLayout(new BoxLayout(this, BoxLayout.X_AXIS));
            setMaximumSize(new Dimension(Integer.MAX_VALUE, 38));
            setAlignmentX(0f);

            add(fixedLabel(icon, 15, TEXT, false, 24));
            add(Box.createHorizontalStrut(2));
            add(fixedLabel(lbl, 12, TEXT, true, 130));
            add(Box.createHorizontalStrut(6));

            slider = darkSlider(0, 60, defDelay, GOLD);
            add(slider);
            add(Box.createHorizontalStrut(8));

            field = numField(defDelay, 46);
            field.setForeground(GOLD);
            add(field);
            add(Box.createHorizontalStrut(6));

            secLabel = new JLabel(defDelay + "s");
            secLabel.setFont(new Font("Consolas", Font.BOLD, 11));
            secLabel.setForeground(GOLD);
            secLabel.setPreferredSize(new Dimension(32, 20));
            add(secLabel);

            slider.addChangeListener(e -> {
                if (updating) return;
                updating = true;
                field.setText(String.valueOf(slider.getValue()));
                secLabel.setText(slider.getValue() + "s");
                updating = false;
                cb.run();
            });
            field.getDocument().addDocumentListener(new DocListener(() -> {
                if (updating) return;
                try {
                    int v = Math.max(0, Math.min(60, Integer.parseInt(field.getText())));
                    updating = true; slider.setValue(v); secLabel.setText(v + "s"); updating = false;
                    cb.run();
                } catch (NumberFormatException ignored) {}
            }));
        }

        int getDelay() { try { return Integer.parseInt(field.getText()); } catch (Exception e) { return 0; } }
        void setVal(int v) {
            updating = true;
            slider.setValue(v); field.setText(String.valueOf(v)); secLabel.setText(v + "s");
            updating = false;
        }
    }

    // ══════════════════════════════════════════════════════════════════════════
    // INNER WIDGET: SpellRow
    // ══════════════════════════════════════════════════════════════════════════
    class SpellRow extends JPanel {
        private final JSlider    countSlider, delaySlider;
        private final JTextField countField, delayField;
        private final Runnable   cb;
        private boolean updating;

        SpellRow(String icon, String lbl, int defCount, int defDelay, Runnable cb) {
            this.cb = cb;
            setBackground(SURF2);
            setBorder(new CompoundBorder(
                new MatteBorder(1, 1, 1, 1, BORDER),
                new EmptyBorder(6, 10, 6, 10)
            ));
            setLayout(new BoxLayout(this, BoxLayout.Y_AXIS));
            setAlignmentX(0f);

            // Title row
            JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 0));
            top.setBackground(SURF2);
            top.setAlignmentX(0f);
            top.add(label(icon, 15, TEXT, false));
            top.add(label(lbl, 12, TEXT, true));
            add(top); add(vgap(2));

            // Count row
            JPanel cr = sliderRow(SURF2);
            cr.add(fixedLabel("COUNT", 9, ELIXIR, true, 44));
            countSlider = darkSlider(0, 10, defCount, ELIXIR);
            cr.add(countSlider); cr.add(Box.createHorizontalStrut(8));
            countField = numField(defCount, 44);
            countField.setForeground(ELIXIR);
            cr.add(countField);
            add(cr); add(vgap(2));

            // Delay row
            JPanel dr = sliderRow(SURF2);
            dr.add(fixedLabel("DELAY", 9, TEAL, true, 44));
            delaySlider = darkSlider(0, 120, defDelay, TEAL);
            dr.add(delaySlider); dr.add(Box.createHorizontalStrut(8));
            delayField = numField(defDelay, 44);
            delayField.setForeground(TEAL);
            dr.add(delayField);
            add(dr); add(vgap(4));

            countSlider.addChangeListener(e -> {
                if (updating) return;
                updating = true; countField.setText(String.valueOf(countSlider.getValue())); updating = false; cb.run();
            });
            countField.getDocument().addDocumentListener(new DocListener(() -> {
                if (updating) return;
                try { int v = Math.max(0, Math.min(10, Integer.parseInt(countField.getText())));
                    updating = true; countSlider.setValue(v); updating = false; cb.run(); }
                catch (NumberFormatException ignored) {}
            }));
            delaySlider.addChangeListener(e -> {
                if (updating) return;
                updating = true; delayField.setText(String.valueOf(delaySlider.getValue())); updating = false; cb.run();
            });
            delayField.getDocument().addDocumentListener(new DocListener(() -> {
                if (updating) return;
                try { int v = Math.max(0, Math.min(120, Integer.parseInt(delayField.getText())));
                    updating = true; delaySlider.setValue(v); updating = false; cb.run(); }
                catch (NumberFormatException ignored) {}
            }));
        }

        JPanel sliderRow(Color bg) {
            JPanel r = new JPanel(new FlowLayout(FlowLayout.LEFT, 4, 0));
            r.setBackground(bg); r.setAlignmentX(0f);
            return r;
        }

        int getCount() { try { return Integer.parseInt(countField.getText()); } catch (Exception e) { return 0; } }
        int getDelay() { try { return Integer.parseInt(delayField.getText()); } catch (Exception e) { return 0; } }
        void setVal(int count, int delay) {
            updating = true;
            countSlider.setValue(count); countField.setText(String.valueOf(count));
            delaySlider.setValue(delay); delayField.setText(String.valueOf(delay));
            updating = false;
        }
    }

    // ══════════════════════════════════════════════════════════════════════════
    // WIDGET FACTORIES
    // ══════════════════════════════════════════════════════════════════════════
    JLabel fixedLabel(String txt, int sz, Color fg, boolean bold, int w) {
        JLabel l = label(txt, sz, fg, bold);
        l.setPreferredSize(new Dimension(w, 20));
        l.setMinimumSize(new Dimension(w, 20));
        l.setMaximumSize(new Dimension(w, 20));
        return l;
    }

    JSlider darkSlider(int min, int max, int val, Color accent) {
        JSlider sl = new JSlider(min, max, val);
        sl.setBackground(SURF2);
        sl.setForeground(accent);
        sl.setOpaque(true);
        sl.setPaintTicks(false);
        sl.setPaintLabels(false);
        sl.setUI(new BasicSliderUI(sl) {
            public void paintTrack(Graphics g) {
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                Rectangle t = trackRect;
                g2.setColor(BORDER);
                g2.fillRoundRect(t.x, t.y + t.height/2 - 3, t.width, 6, 3, 3);
                int filled = thumbRect.x - t.x + thumbRect.width/2;
                g2.setColor(accent);
                g2.fillRoundRect(t.x, t.y + t.height/2 - 3, filled, 6, 3, 3);
            }
            public void paintThumb(Graphics g) {
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g2.setColor(accent);
                g2.fillOval(thumbRect.x, thumbRect.y+2, thumbRect.width-2, thumbRect.height-4);
            }
            public void paintFocus(Graphics g) {}
        });
        return sl;
    }

    JTextField numField(int val, int w) {
        JTextField f = new JTextField(String.valueOf(val));
        f.setFont(new Font("Consolas", Font.BOLD, 12));
        f.setBackground(BG);
        f.setForeground(TEXT);
        f.setCaretColor(TEXT);
        f.setBorder(new CompoundBorder(
            new LineBorder(BORDER),
            new EmptyBorder(2, 4, 2, 4)
        ));
        f.setHorizontalAlignment(JTextField.CENTER);
        f.setPreferredSize(new Dimension(w, 26));
        f.setMaximumSize(new Dimension(w, 26));
        f.setMinimumSize(new Dimension(w, 26));
        return f;
    }

    JToggleButton buildToggle(boolean on) {
        JToggleButton tb = new JToggleButton(on ? "ON" : "OFF", on);
        tb.setFont(font(9, true));
        tb.setBackground(on ? SUCCESS : SURF2);
        tb.setForeground(on ? BG : MUTED);
        tb.setBorderPainted(false);
        tb.setFocusPainted(false);
        tb.setOpaque(true);
        tb.setPreferredSize(new Dimension(42, 22));
        tb.setMaximumSize(new Dimension(42, 22));
        tb.addChangeListener(e -> {
            boolean s = tb.isSelected();
            tb.setText(s ? "ON" : "OFF");
            tb.setBackground(s ? SUCCESS : SURF2);
            tb.setForeground(s ? BG : MUTED);
        });
        return tb;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // DOC LISTENER HELPER
    // ══════════════════════════════════════════════════════════════════════════
    record DocListener(Runnable r) implements javax.swing.event.DocumentListener {
        public void insertUpdate(javax.swing.event.DocumentEvent e)  { r.run(); }
        public void removeUpdate(javax.swing.event.DocumentEvent e)  { r.run(); }
        public void changedUpdate(javax.swing.event.DocumentEvent e) { r.run(); }
    }
}
