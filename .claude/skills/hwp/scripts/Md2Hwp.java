import java.awt.image.BufferedImage;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.imageio.ImageIO;

import kr.dogfoot.hwplib.object.HWPFile;
import kr.dogfoot.hwplib.object.bodytext.ParagraphListInterface;
import kr.dogfoot.hwplib.object.bodytext.Section;
import kr.dogfoot.hwplib.object.bodytext.control.ControlSectionDefine;
import kr.dogfoot.hwplib.object.bodytext.control.ControlTable;
import kr.dogfoot.hwplib.object.bodytext.control.ControlType;
import kr.dogfoot.hwplib.object.bodytext.control.ctrlheader.CtrlHeaderGso;
import kr.dogfoot.hwplib.object.bodytext.control.ctrlheader.gso.*;
import kr.dogfoot.hwplib.object.bodytext.control.ctrlheader.sectiondefine.TextDirection;
import kr.dogfoot.hwplib.object.bodytext.control.gso.ControlPicture;
import kr.dogfoot.hwplib.object.bodytext.control.gso.GsoControlType;
import kr.dogfoot.hwplib.object.bodytext.control.gso.shapecomponent.ShapeComponentNormal;
import kr.dogfoot.hwplib.object.bodytext.control.gso.shapecomponent.lineinfo.LineType;
import kr.dogfoot.hwplib.object.bodytext.control.gso.shapecomponenteach.ShapeComponentPicture;
import kr.dogfoot.hwplib.object.bodytext.control.gso.textbox.LineChange;
import kr.dogfoot.hwplib.object.bodytext.control.gso.textbox.TextVerticalAlignment;
import kr.dogfoot.hwplib.object.bodytext.control.sectiondefine.PageDef;
import kr.dogfoot.hwplib.object.bodytext.control.table.*;
import kr.dogfoot.hwplib.object.bodytext.paragraph.Paragraph;
import kr.dogfoot.hwplib.object.bodytext.paragraph.header.ParaHeader;
import kr.dogfoot.hwplib.object.bodytext.paragraph.lineseg.LineSegItem;
import kr.dogfoot.hwplib.object.bodytext.paragraph.text.HWPChar;
import kr.dogfoot.hwplib.object.bodytext.paragraph.text.HWPCharType;
import kr.dogfoot.hwplib.object.bodytext.paragraph.text.ParaText;
import kr.dogfoot.hwplib.object.docinfo.BinData;
import kr.dogfoot.hwplib.object.docinfo.BorderFill;
import kr.dogfoot.hwplib.object.docinfo.CharShape;
import kr.dogfoot.hwplib.object.docinfo.DocInfo;
import kr.dogfoot.hwplib.object.docinfo.FaceName;
import kr.dogfoot.hwplib.object.docinfo.ParaShape;
import kr.dogfoot.hwplib.object.docinfo.bindata.BinDataCompress;
import kr.dogfoot.hwplib.object.docinfo.bindata.BinDataState;
import kr.dogfoot.hwplib.object.docinfo.bindata.BinDataType;
import kr.dogfoot.hwplib.object.docinfo.borderfill.*;
import kr.dogfoot.hwplib.object.docinfo.borderfill.fillinfo.PatternFill;
import kr.dogfoot.hwplib.object.docinfo.borderfill.fillinfo.PatternType;
import kr.dogfoot.hwplib.object.docinfo.parashape.Alignment;
import kr.dogfoot.hwplib.object.docinfo.parashape.LineDivideForEnglish;
import kr.dogfoot.hwplib.object.docinfo.parashape.LineDivideForHangul;
import kr.dogfoot.hwplib.tool.blankfilemaker.BlankFileMaker;
import kr.dogfoot.hwplib.writer.HWPWriter;

/**
 * 마크다운(제목/부제목/목록/번호 목록/표/안내 상자/그림)을 HWP 5.0 문서로 변환한다.
 *
 * 사용법: java -cp hwplib-1.1.11.jar Md2Hwp.java [--compact] [--font 글꼴] input.md output.hwp
 *   --compact  한 장 요약용으로 글자·간격을 줄인 양식
 *   --font     본문 글꼴 이름 (기본: 맑은 고딕, 없는 환경에서는 함초롬돋움으로 대체)
 *
 * 문단마다 줄 배치 정보(LINE_SEG)를 한컴 방식으로 계산해 넣고, 예상 쪽수를 출력한다.
 */
public class Md2Hwp {
    // ---- 단위 ----
    static int mm(double v) { return (int) Math.round(v * 7200.0 / 25.4); }
    static int pt(double v) { return (int) Math.round(v * 100); }
    static double toMm(int hwp) { return hwp * 25.4 / 7200.0; }
    /** RGB hex -> HWP COLORREF(0x00BBGGRR) */
    static long rgb(String hex) {
        int v = Integer.parseInt(hex, 16);
        int r = (v >> 16) & 0xff, g = (v >> 8) & 0xff, b = v & 0xff;
        return ((long) b << 16) | ((long) g << 8) | r;
    }

    // ---- 쪽 설정 (A4, 좌우 여백 22mm, 본문 위·아래 22mm) ----
    static final int PAPER_W = 59528, PAPER_H = 84188;
    static final int MARGIN_LR = mm(22);
    static final int TOP = mm(12), HEADER = mm(10), BOTTOM = mm(12), FOOTER = mm(10);
    static final int CONTENT_W = PAPER_W - 2 * MARGIN_LR;
    static final int BODY_H = PAPER_H - TOP - HEADER - BOTTOM - FOOTER;

    static final String BRAND = "8B2E16";

    final boolean compact;
    final String fontName;

    HWPFile hwp;
    DocInfo di;
    Section sec;
    Path baseDir;
    int instanceSeed = 0x3A5C0000;
    int zOrder = 0;
    int fontId;
    final List<String> warnings = new ArrayList<>();

    // 글자 모양 id
    int csBody, csBodyBold, csTitle, csSub, csH1, csH2, csCell, csCellBold, csCellHead, csNote, csNoteBold;
    // 문단 모양 id
    int psBody, psTitle, psSub, psH1, psH2, psBullet, psStep, psStepKeep, psImage, psTableHolder, psCell, psCellCenter;
    // 테두리/배경 id
    int bfNone, bfCellHead, bfCellOdd, bfCellEven, bfNote;

    /** 글자 모양 id -> (크기 HWPUNIT, 굵게) */
    final Map<Integer, int[]> csInfo = new HashMap<>();
    /** 문단 모양 id -> (왼쪽 여백, 들여쓰기, 위 간격, 아래 간격, 줄 간격 %, 다음 문단과 함께) 실제 HWPUNIT */
    final Map<Integer, int[]> psInfo = new HashMap<>();
    /** 문단별 배치 정보 */
    final Map<Paragraph, Layout> layouts = new IdentityHashMap<>();

    static class Run {
        final String text; final int cs;
        Run(String t, int c) { text = t; cs = c; }
    }

    /** 글자 문단이면 runs, 개체(그림/표) 문단이면 objHeight를 쓴다. */
    static class Layout {
        List<Run> runs;
        int objHeight = -1;
        int paraShape;
        int textOffset; // 본문 글자 앞에 있는 컨트롤 문자(WCHAR) 수 (첫 문단의 구역/단 정의 등)
    }

    Md2Hwp(boolean compact, String fontName) {
        this.compact = compact;
        this.fontName = fontName;
    }

    static void usage() {
        System.err.println("사용법: java -cp hwplib-1.1.11.jar Md2Hwp.java [--compact] [--font 글꼴] input.md output.hwp");
    }

    public static void main(String[] args) throws Exception {
        boolean compact = false;
        String font = "맑은 고딕";
        List<String> pos = new ArrayList<>();
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--compact" -> compact = true;
                case "--font" -> font = args[++i];
                case "-h", "--help" -> { usage(); return; }
                default -> pos.add(args[i]);
            }
        }
        if (pos.size() != 2) { usage(); System.exit(2); }
        new Md2Hwp(compact, font).convert(Path.of(pos.get(0)), Path.of(pos.get(1)));
    }

    // ================================================================ 변환
    void convert(Path md, Path out) throws Exception {
        baseDir = md.toAbsolutePath().getParent();
        hwp = BlankFileMaker.make();
        di = hwp.getDocInfo();
        sec = hwp.getBodyText().getSectionList().get(0);
        setupPage();
        setupFonts();
        setupCharShapes();
        setupParaShapes();
        setupBorderFills();

        List<String> raw = Files.readAllLines(md, StandardCharsets.UTF_8);
        List<String> lines = new ArrayList<>();
        for (String l : raw) lines.add(l.replace("️", "").replace("\t", "    "));

        Pattern img = Pattern.compile("!\\[([^\\]]*)\\]\\(([^)]+)\\)");
        Pattern num = Pattern.compile("^(\\d+)\\.\\s+(.*)$");
        Pattern sub = Pattern.compile("^\\*([^*].*[^*]|[^*])\\*$");
        for (int i = 0; i < lines.size(); i++) {
            String line = lines.get(i);
            String s = line.strip();
            if (s.isEmpty() || s.startsWith("<!--")) continue;

            Matcher m = img.matcher(s);
            if (m.matches()) {
                String alt = m.group(1);
                double widthMm = -1;
                int bar = alt.lastIndexOf('|');
                if (bar >= 0) {
                    try { widthMm = Double.parseDouble(alt.substring(bar + 1).replace("mm", "").strip()); } catch (NumberFormatException ignored) { }
                    alt = alt.substring(0, bar).strip();
                }
                boolean indented = line.startsWith("  ");
                int w = widthMm > 0 ? Math.min(mm(widthMm), CONTENT_W) : (indented ? mm(100) : CONTENT_W);
                File f = baseDir.resolve(m.group(2)).toFile();
                if (!f.isFile()) { warnings.add("그림 파일 없음: " + m.group(2)); continue; }
                Paragraph p = bodyPara(psImage);
                int h = insertPicture(p, f, w, alt);
                objectLayout(p, psImage, h);
                continue;
            }
            if (s.startsWith("# ")) { bodyText(psTitle, runs(s.substring(2), csTitle, csTitle)); continue; }
            if (s.startsWith("## ")) { bodyText(psH1, runs(s.substring(3), csH1, csH1)); continue; }
            if (s.startsWith("### ")) { bodyText(psH2, runs(s.substring(4), csH2, csH2)); continue; }
            if (sub.matcher(s).matches()) { bodyText(psSub, runs(s.substring(1, s.length() - 1), csSub, csSub)); continue; }
            if (s.startsWith(">")) {
                List<List<Run>> paras = new ArrayList<>();
                while (i < lines.size() && lines.get(i).strip().startsWith(">")) {
                    String t = lines.get(i).strip().substring(1).strip();
                    if (!t.isEmpty()) paras.add(runs(t, csNote, csNoteBold));
                    i++;
                }
                i--;
                if (!paras.isEmpty()) noteBox(paras);
                continue;
            }
            if (s.startsWith("|")) {
                List<String[]> rows = new ArrayList<>();
                while (i < lines.size() && lines.get(i).strip().startsWith("|")) {
                    String row = lines.get(i).strip();
                    row = row.substring(1, row.length() - (row.endsWith("|") && row.length() > 1 ? 1 : 0));
                    String[] cells = row.split("\\|", -1);
                    for (int k = 0; k < cells.length; k++) cells[k] = cells[k].strip();
                    boolean sep = true;
                    for (String c : cells) if (!c.matches(":?-+:?")) sep = false;
                    if (!sep) rows.add(cells);
                    i++;
                }
                i--;
                if (!rows.isEmpty()) table(rows);
                continue;
            }
            if (s.startsWith("- ") || s.startsWith("* ")) {
                List<Run> r = new ArrayList<>();
                r.add(new Run("•  ", csBody));
                r.addAll(runs(s.substring(2), csBody, csBodyBold));
                bodyText(psBullet, r);
                continue;
            }
            Matcher nm = num.matcher(s);
            if (nm.matches()) {
                List<Run> r = new ArrayList<>();
                r.add(new Run(nm.group(1) + ".  ", csBodyBold));
                r.addAll(runs(nm.group(2), csBody, csBodyBold));
                // 바로 다음 내용이 그림이면 설명과 그림이 다른 쪽으로 갈라지지 않게 묶는다.
                boolean nextIsImage = false;
                for (int k = i + 1; k < lines.size(); k++) {
                    String t = lines.get(k).strip();
                    if (t.isEmpty()) continue;
                    nextIsImage = img.matcher(t).matches();
                    break;
                }
                bodyText(nextIsImage ? psStepKeep : psStep, r);
                continue;
            }
            bodyText(psBody, runs(s, csBody, csBodyBold));
        }
        int[] pages = layoutList(sec, CONTENT_W, true);
        finishList(sec);
        HWPWriter.toFile(hwp, out.toString());
        for (String w : warnings) System.out.println("경고: " + w);
        System.out.printf("저장: %s%n예상 쪽수: %d (마지막 쪽 사용 %.0fmm / %.0fmm)%n",
                out, pages[0], toMm(pages[1]), toMm(BODY_H));
    }

    // ================================================================ 문서 설정
    void setupPage() {
        ControlSectionDefine csd = (ControlSectionDefine) sec.getParagraph(0).getControlList().get(0);
        PageDef pd = csd.getPageDef();
        pd.setPaperWidth(PAPER_W);
        pd.setPaperHeight(PAPER_H);
        pd.setLeftMargin(MARGIN_LR);
        pd.setRightMargin(MARGIN_LR);
        pd.setTopMargin(TOP);
        pd.setHeaderMargin(HEADER);
        pd.setBottomMargin(BOTTOM);
        pd.setFooterMargin(FOOTER);
        pd.setGutterMargin(0);
    }

    /** 7개 언어별 글꼴 목록에 본문 글꼴을 추가한다. 함초롬돋움/함초롬바탕은 이미 있으니 그대로 쓴다. */
    void setupFonts() {
        List<List<FaceName>> lists = List.of(
                di.getHangulFaceNameList(), di.getEnglishFaceNameList(), di.getHanjaFaceNameList(),
                di.getJapaneseFaceNameList(), di.getEtcFaceNameList(), di.getSymbolFaceNameList(),
                di.getUserFaceNameList());
        for (List<FaceName> list : lists) {
            int found = -1;
            for (int k = 0; k < list.size(); k++) if (fontName.equals(list.get(k).getName())) found = k;
            if (found >= 0) { fontId = found; continue; }
            FaceName f = list.get(0).clone(); // 함초롬돋움 설정을 바탕으로
            f.setName(fontName);
            f.setBaseFontName("함초롬돋움");   // 글꼴이 없을 때 대신 쓸 글꼴
            list.add(f);
            fontId = list.size() - 1;
        }
    }

    int charShape(double sizePt, boolean bold, String color) {
        CharShape cs = di.getCharShapeList().get(0).clone();
        di.getCharShapeList().add(cs);
        cs.getFaceNameIds().setForAll(fontId);
        cs.setBaseSize(pt(sizePt));
        cs.getProperty().setBold(bold);
        cs.getCharColor().setValue(rgb(color));
        int id = di.getCharShapeList().size() - 1;
        csInfo.put(id, new int[]{pt(sizePt), bold ? 1 : 0});
        return id;
    }

    void setupCharShapes() {
        double body = compact ? 10 : 11, cell = compact ? 9.5 : 10.5;
        csBody = charShape(body, false, "222222");
        csBodyBold = charShape(body, true, "222222");
        csTitle = charShape(compact ? 18 : 20, true, BRAND);
        csSub = charShape(body, false, "666666");
        csH1 = charShape(compact ? 12.5 : 15, true, BRAND);
        csH2 = charShape(compact ? 11 : 12.5, true, "333333");
        csCell = charShape(cell, false, "222222");
        csCellBold = charShape(cell, true, "222222");
        csCellHead = charShape(cell, true, "FFFFFF");
        csNote = charShape(cell, false, "5A3A10");
        csNoteBold = charShape(cell, true, "5A3A10");
    }

    /**
     * 한글의 들여쓰기 규칙: indent > 0 이면 첫 줄만 안쪽으로, indent < 0(내어쓰기)이면
     * 첫 줄은 왼쪽 여백에서 시작하고 둘째 줄부터 |indent| 만큼 안쪽에서 시작한다.
     * 문단 모양의 여백·들여쓰기·간격 값은 HWPUNIT의 2배로 저장한다.
     */
    int paraShape(Alignment align, int lineSpacePct, double leftPt, double indentPt,
                  double beforePt, double afterPt, boolean keepNext) {
        ParaShape ps = di.getParaShapeList().get(3).clone(); // 바탕글 문단 모양
        di.getParaShapeList().add(ps);
        ps.getProperty1().setAlignment(align);
        ps.getProperty1().setTogetherNextPara(keepNext);
        ps.getProperty1().setLineDivideForHangul(LineDivideForHangul.ByWord);
        ps.getProperty1().setLineDivideForEnglish(LineDivideForEnglish.ByWord);
        ps.setLineSpace(lineSpacePct);
        ps.setLineSpace2(lineSpacePct);
        ps.setLeftMargin(pt(leftPt) * 2);
        ps.setRightMargin(0);
        ps.setIndent(pt(indentPt) * 2);
        ps.setTopParaSpace(pt(beforePt) * 2);
        ps.setBottomParaSpace(pt(afterPt) * 2);
        int id = di.getParaShapeList().size() - 1;
        psInfo.put(id, new int[]{pt(leftPt), pt(indentPt), pt(beforePt), pt(afterPt), lineSpacePct, keepNext ? 1 : 0});
        return id;
    }

    void setupParaShapes() {
        if (compact) {
            psBody = paraShape(Alignment.Justify, 145, 0, 0, 0, 2, false);
            psTitle = paraShape(Alignment.Left, 125, 0, 0, 0, 2, true);
            psSub = paraShape(Alignment.Left, 130, 0, 0, 0, 6, true);
            psH1 = paraShape(Alignment.Left, 125, 0, 0, 6, 3, true);
            psH2 = paraShape(Alignment.Left, 125, 0, 0, 5, 2, true);
            psBullet = paraShape(Alignment.Justify, 145, 4, -13, 0, 1.5, false);
            psStep = paraShape(Alignment.Justify, 145, 0, -15, 0, 1.5, false);
            psStepKeep = paraShape(Alignment.Justify, 145, 0, -15, 0, 1.5, true);
            psImage = paraShape(Alignment.Center, 100, 0, 0, 2, 5, false);
            psTableHolder = paraShape(Alignment.Left, 100, 0, 0, 2, 5, false);
            psCell = paraShape(Alignment.Left, 135, 0, 0, 0, 0, false);
            psCellCenter = paraShape(Alignment.Center, 135, 0, 0, 0, 0, false);
        } else {
            psBody = paraShape(Alignment.Justify, 160, 0, 0, 0, 4, false);
            psTitle = paraShape(Alignment.Left, 130, 0, 0, 10, 4, true);
            psSub = paraShape(Alignment.Left, 140, 0, 0, 0, 8, true);
            psH1 = paraShape(Alignment.Left, 130, 0, 0, 16, 6, true);
            psH2 = paraShape(Alignment.Left, 130, 0, 0, 8, 4, true);
            psBullet = paraShape(Alignment.Justify, 160, 6, -14, 0, 3, false);
            psStep = paraShape(Alignment.Justify, 160, 0, -17, 6, 4, false);
            psStepKeep = paraShape(Alignment.Justify, 160, 0, -17, 6, 4, true);
            psImage = paraShape(Alignment.Center, 100, 0, 0, 2, 8, false);
            psTableHolder = paraShape(Alignment.Left, 100, 0, 0, 4, 10, false);
            psCell = paraShape(Alignment.Left, 140, 0, 0, 0, 0, false);
            psCellCenter = paraShape(Alignment.Center, 140, 0, 0, 0, 0, false);
        }
    }

    int borderFill(BorderType type, long lineColor, Long fill) {
        BorderFill bf = di.addNewBorderFill();
        bf.getProperty().set3DEffect(false);
        bf.getProperty().setShadowEffect(false);
        bf.getProperty().setSlashDiagonalShape(SlashDiagonalShape.None);
        bf.getProperty().setBackSlashDiagonalShape(BackSlashDiagonalShape.None);
        for (EachBorder b : new EachBorder[]{bf.getLeftBorder(), bf.getRightBorder(), bf.getTopBorder(), bf.getBottomBorder()}) {
            b.setType(type);
            b.setThickness(BorderThickness.MM0_12);
            b.getColor().setValue(lineColor);
        }
        bf.getDiagonalBorder().setType(BorderType.None);
        bf.getDiagonalBorder().setThickness(BorderThickness.MM0_12);
        bf.getDiagonalBorder().getColor().setValue(0);
        bf.getFillInfo().getType().setPatternFill(true);
        bf.getFillInfo().createPatternFill();
        PatternFill pf = bf.getFillInfo().getPatternFill();
        pf.setPatternType(PatternType.None);
        pf.getBackColor().setValue(fill == null ? -1 : fill);
        pf.getPatternColor().setValue(0);
        return di.getBorderFillList().size(); // 테두리/배경 id는 1부터 시작
    }

    void setupBorderFills() {
        bfNone = borderFill(BorderType.None, 0, null);
        long line = rgb("8C8C8C");
        bfCellHead = borderFill(BorderType.Solid, line, rgb(BRAND));
        bfCellOdd = borderFill(BorderType.Solid, line, null);
        bfCellEven = borderFill(BorderType.Solid, line, rgb("F7F2EE"));
        bfNote = borderFill(BorderType.None, 0, rgb("FFF4E5"));
    }

    // ================================================================ 문단
    Paragraph newPara(ParagraphListInterface list, int paraShapeId) {
        Paragraph p = list.addNewParagraph();
        ParaHeader ph = p.getHeader();
        ph.setParaShapeId(paraShapeId);
        ph.setStyleId((short) 0);
        ph.getDivideSort().setValue((short) 0);
        ph.setRangeTagCount(0);
        ph.setInstanceID(0);
        ph.setIsMergedByTrack(0);
        return p;
    }

    boolean firstParaUsed = false;

    /**
     * 본문에 쓸 다음 문단. 첫 블록은 구역/단 정의가 들어 있는 첫 문단을 그대로 써서
     * 맨 위에 빈 줄이 생기지 않게 한다(한글이 저장하는 방식과 같음).
     */
    Paragraph bodyPara(int paraShapeId) {
        if (!firstParaUsed) {
            firstParaUsed = true;
            Paragraph p = sec.getParagraph(0);
            p.getHeader().setParaShapeId(paraShapeId);
            return p;
        }
        Paragraph p = newPara(sec, paraShapeId);
        p.createText();
        return p;
    }

    Paragraph bodyText(int paraShapeId, List<Run> runs) {
        return textParaInto(bodyPara(paraShapeId), paraShapeId, runs);
    }

    /** **굵게** 표시를 글자 모양 구간으로 나눈다. */
    static List<Run> runs(String text, int normal, int bold) {
        List<Run> out = new ArrayList<>();
        Matcher m = Pattern.compile("\\*\\*([^*]+)\\*\\*").matcher(text);
        int last = 0;
        while (m.find()) {
            if (m.start() > last) out.add(new Run(text.substring(last, m.start()), normal));
            out.add(new Run(m.group(1), bold));
            last = m.end();
        }
        if (last < text.length()) out.add(new Run(text.substring(last), normal));
        if (out.isEmpty()) out.add(new Run("", normal));
        return out;
    }

    static int textLength(ParaText t) {
        int n = t.getCharSize();
        List<HWPChar> l = t.getCharList();
        if (!l.isEmpty() && l.get(l.size() - 1).getCode() == 0x0d) n -= 1;
        return n;
    }

    /** UTF-16 단위 그대로 글자를 넣고 문단 끝 표시(0x0D)를 맨 뒤에 둔다 (한글은 UTF-16으로 저장). */
    static void appendText(ParaText t, String s) {
        List<HWPChar> l = t.getCharList();
        if (!l.isEmpty() && l.get(l.size() - 1).getCode() == 0x0d) l.remove(l.size() - 1);
        for (int k = 0; k < s.length(); k++) t.addNewNormalChar().setCode((short) s.charAt(k));
        t.addNewNormalChar().setCode((short) 0x0d);
    }

    Paragraph textPara(ParagraphListInterface list, int paraShapeId, List<Run> runs) {
        Paragraph p = newPara(list, paraShapeId);
        p.createText();
        return textParaInto(p, paraShapeId, runs);
    }

    /** 문단 끝에 글자를 붙인다. 첫 글자 모양 구간은 항상 0에서 시작해야 한다(앞의 컨트롤 문자 포함). */
    Paragraph textParaInto(Paragraph p, int paraShapeId, List<Run> runs) {
        if (p.getText() == null) p.createText();
        int offset = textLength(p.getText());
        p.createCharShape();
        int lastCs = -1;
        for (Run r : runs) {
            if (r.text.isEmpty()) continue;
            int pos = lastCs == -1 ? 0 : textLength(p.getText());
            if (r.cs != lastCs) {
                p.getCharShape().addParaCharShape(pos, r.cs);
                lastCs = r.cs;
            }
            appendText(p.getText(), r.text);
        }
        if (p.getCharShape().getPositonShapeIdPairList().isEmpty()) p.getCharShape().addParaCharShape(0, runs.get(0).cs);
        Layout lo = new Layout();
        lo.runs = runs;
        lo.paraShape = paraShapeId;
        lo.textOffset = offset;
        layouts.put(p, lo);
        return p;
    }

    void objectLayout(Paragraph p, int paraShapeId, int objHeight) {
        Layout lo = new Layout();
        lo.objHeight = objHeight;
        lo.paraShape = paraShapeId;
        layouts.put(p, lo);
        if (p.getCharShape() == null) {
            p.createCharShape();
            p.getCharShape().addParaCharShape(0, csBody);
        }
    }

    // ================================================================ 그림
    /** 문단에 '글자처럼 취급' 그림을 넣고 높이(HWPUNIT)를 돌려준다. */
    int insertPicture(Paragraph p, File f, int width, String alt) throws Exception {
        byte[] bytes = Files.readAllBytes(f.toPath());
        BufferedImage bi = ImageIO.read(f);
        if (bi == null) throw new IllegalArgumentException("그림을 읽을 수 없음: " + f);
        int pxW = bi.getWidth(), pxH = bi.getHeight();
        int height = (int) Math.round((double) width * pxH / pxW);
        String name = f.getName();
        String ext = name.substring(name.lastIndexOf('.') + 1).toLowerCase();
        if (ext.equals("jpeg")) ext = "jpg";

        int streamIndex = hwp.getBinData().getEmbeddedBinaryDataList().size() + 1;
        String streamName = "BIN" + String.format("%04X", streamIndex) + "." + ext;
        hwp.getBinData().addNewEmbeddedBinaryData(streamName, bytes, BinDataCompress.ByStorageDefault);
        BinData bd = new BinData();
        bd.getProperty().setType(BinDataType.Embedding);
        bd.getProperty().setCompress(BinDataCompress.ByStorageDefault);
        bd.getProperty().setState(BinDataState.NotAccess);
        bd.setBinDataID(streamIndex);
        bd.setExtensionForEmbedding(ext);
        di.getBinDataList().add(bd);
        int binItemId = di.getBinDataList().size();

        p.getText().addExtendCharForGSO();
        ControlPicture pic = (ControlPicture) p.addNewGsoControl(GsoControlType.Picture);
        int instanceId = instanceSeed++;

        CtrlHeaderGso h = pic.getHeader();
        GsoHeaderProperty prop = h.getProperty();
        prop.setLikeWord(true);            // 글자처럼 취급
        prop.setApplyLineSpace(false);
        prop.setVertRelTo(VertRelTo.Para);
        prop.setVertRelativeArrange(RelativeArrange.TopOrLeft);
        prop.setHorzRelTo(HorzRelTo.Para);
        prop.setHorzRelativeArrange(RelativeArrange.TopOrLeft);
        prop.setVertRelToParaLimit(true);
        prop.setAllowOverlap(false);
        prop.setWidthCriterion(WidthCriterion.Absolute);   // 크기 기준이 '종이'면 % 로 해석되어 커진다
        prop.setHeightCriterion(HeightCriterion.Absolute);
        prop.setProtectSize(false);
        prop.setTextFlowMethod(TextFlowMethod.TakePlace);
        prop.setTextHorzArrange(TextHorzArrange.BothSides);
        prop.setObjectNumberSort(ObjectNumberSort.Figure);
        h.setxOffset(0);
        h.setyOffset(0);
        h.setWidth(width);
        h.setHeight(height);
        h.setzOrder(zOrder++);
        h.setOutterMarginLeft(0);
        h.setOutterMarginRight(0);
        h.setOutterMarginTop(0);
        h.setOutterMarginBottom(0);
        h.setInstanceId(instanceId);
        h.setPreventPageDivide(false);
        h.getExplanation().fromUTF16LEString(alt);

        ShapeComponentNormal sc = (ShapeComponentNormal) pic.getShapeComponent();
        sc.setOffsetX(0);
        sc.setOffsetY(0);
        sc.setGroupingCount(0);
        sc.setLocalFileVersion(1);
        sc.setWidthAtCreate(width);
        sc.setHeightAtCreate(height);
        sc.setWidthAtCurrent(width);
        sc.setHeightAtCurrent(height);
        sc.setRotateAngle(0);
        sc.setRotateXCenter(width / 2);
        sc.setRotateYCenter(height / 2);
        sc.setMatrixsNormal();   // 이동·크기·회전 행렬(한컴 파일과 같은 196바이트 형태)

        ShapeComponentPicture scp = pic.getShapeComponentPicture();
        scp.getBorderColor().setValue(0);
        scp.setBorderThickness(0);
        scp.getBorderProperty().setLineType(LineType.None);
        scp.getLeftTop().setX(0);
        scp.getLeftTop().setY(0);
        scp.getRightTop().setX(width);
        scp.getRightTop().setY(0);
        scp.getRightBottom().setX(width);
        scp.getRightBottom().setY(height);
        scp.getLeftBottom().setX(0);
        scp.getLeftBottom().setY(height);
        // 자르기 영역 = 원본 이미지 전체 (픽셀 x 75 HWPUNIT, 96DPI 기준)
        scp.setLeftAfterCutting(0);
        scp.setTopAfterCutting(0);
        scp.setRightAfterCutting(pxW * 75);
        scp.setBottomAfterCutting(pxH * 75);
        scp.getInnerMargin().setLeft(0);
        scp.getInnerMargin().setRight(0);
        scp.getInnerMargin().setTop(0);
        scp.getInnerMargin().setBottom(0);
        scp.getPictureInfo().setBrightness((byte) 0);
        scp.getPictureInfo().setContrast((byte) 0);
        scp.getPictureInfo().setEffect(kr.dogfoot.hwplib.object.docinfo.borderfill.fillinfo.PictureEffect.RealPicture);
        scp.getPictureInfo().setBinItemID(binItemId);
        scp.setBorderTransparency((short) 0);
        scp.setInstanceId(instanceId);
        scp.setImageWidth(pxW * 75L);
        scp.setImageHeight(pxH * 75L);
        return height;
    }

    // ================================================================ 표
    static class CellSpec {
        final List<List<Run>> paras; final int paraShape; final int borderFill;
        CellSpec(List<List<Run>> p, int ps, int bf) { paras = p; paraShape = ps; borderFill = bf; }
    }

    /** 셀 글자를 '<br>' 기준으로 문단으로 나누고 **굵게**를 반영한다. */
    List<List<Run>> cellParas(String text, int normal, int bold) {
        List<List<Run>> out = new ArrayList<>();
        for (String part : text.split("(?i)<br\\s*/?>", -1)) out.add(runs(part.strip(), normal, bold));
        return out;
    }

    /** 셀 내용의 줄 배치를 먼저 계산해 행 높이를 정한 뒤 '글자처럼 취급' 표를 만든다. */
    void buildTable(CellSpec[][] spec, int[] colW, double padLR, double padTB) {
        int rows = spec.length, cols = colW.length;
        int padX = mm(padLR), padY = mm(padTB);
        int[] rowH = new int[rows];
        for (int r = 0; r < rows; r++) {
            int maxContent = 0;
            for (int c = 0; c < cols; c++) {
                int content = 0;
                for (List<Run> para : spec[r][c].paras)
                    content += measureHeight(para, spec[r][c].paraShape, colW[c] - 2 * padX);
                maxContent = Math.max(maxContent, content);
            }
            rowH[r] = maxContent + 2 * padY;
        }
        int totalW = 0, totalH = 0;
        for (int w : colW) totalW += w;
        for (int h : rowH) totalH += h;

        Paragraph holder = bodyPara(psTableHolder);
        holder.getText().addExtendCharForTable();
        ControlTable t = (ControlTable) holder.addNewControl(ControlType.Table);

        CtrlHeaderGso h = t.getHeader();
        GsoHeaderProperty prop = h.getProperty();
        prop.setLikeWord(true);
        prop.setApplyLineSpace(false);
        prop.setVertRelTo(VertRelTo.Para);
        prop.setVertRelativeArrange(RelativeArrange.TopOrLeft);
        prop.setHorzRelTo(HorzRelTo.Para);
        prop.setHorzRelativeArrange(RelativeArrange.TopOrLeft);
        prop.setVertRelToParaLimit(false);
        prop.setAllowOverlap(false);
        prop.setWidthCriterion(WidthCriterion.Absolute);
        prop.setHeightCriterion(HeightCriterion.Absolute);
        prop.setProtectSize(false);
        prop.setTextFlowMethod(TextFlowMethod.TakePlace);
        prop.setTextHorzArrange(TextHorzArrange.BothSides);
        prop.setObjectNumberSort(ObjectNumberSort.Table);
        h.setxOffset(0);
        h.setyOffset(0);
        h.setWidth(totalW);
        h.setHeight(totalH);
        h.setzOrder(zOrder++);
        h.setOutterMarginLeft(0);
        h.setOutterMarginRight(0);
        h.setOutterMarginTop(0);
        h.setOutterMarginBottom(0);
        h.setInstanceId(instanceSeed++);

        Table tr = t.getTable();
        tr.getProperty().setDivideAtPageBoundary(DivideAtPageBoundary.NoDivide);
        tr.getProperty().setAutoRepeatTitleRow(false);
        tr.setRowCount(rows);
        tr.setColumnCount(cols);
        tr.setCellSpacing(0);
        tr.setLeftInnerMargin(padX);
        tr.setRightInnerMargin(padX);
        tr.setTopInnerMargin(padY);
        tr.setBottomInnerMargin(padY);
        tr.setBorderFillId(bfNone);
        for (int r = 0; r < rows; r++) tr.getCellCountOfRowList().add(cols);

        for (int r = 0; r < rows; r++) {
            Row row = t.addNewRow();
            for (int c = 0; c < cols; c++) {
                Cell cell = row.addNewCell();
                ListHeaderForCell lh = cell.getListHeader();
                lh.setParaCount(spec[r][c].paras.size());
                lh.getProperty().setTextDirection(TextDirection.Horizontal);
                lh.getProperty().setLineChange(LineChange.Normal);
                lh.getProperty().setTextVerticalAlignment(TextVerticalAlignment.Center);
                lh.getProperty().setProtectCell(false);
                lh.getProperty().setEditableAtFormMode(false);
                lh.setColIndex(c);
                lh.setRowIndex(r);
                lh.setColSpan(1);
                lh.setRowSpan(1);
                lh.setWidth(colW[c]);
                lh.setHeight(rowH[r]);
                lh.setLeftMargin(padX);
                lh.setRightMargin(padX);
                lh.setTopMargin(padY);
                lh.setBottomMargin(padY);
                lh.setBorderFillId(spec[r][c].borderFill);
                lh.setTextWidth(colW[c] - 2 * padX);
                lh.setFieldName("");
                for (List<Run> para : spec[r][c].paras) textPara(cell.getParagraphList(), spec[r][c].paraShape, para);
                layoutList(cell.getParagraphList(), colW[c] - 2 * padX, false);
                finishList(cell.getParagraphList());
            }
        }
        objectLayout(holder, psTableHolder, totalH);
    }

    /** 열 너비 자동 계산: 내용이 짧은 열은 필요한 만큼만, 남는 폭은 긴 열에 비례 배분한다. */
    int[] autoColumnWidths(CellSpec[][] spec, int padX) {
        int cols = spec[0].length;
        double[] natural = new double[cols];
        for (CellSpec[] row : spec) {
            for (int c = 0; c < cols; c++) {
                for (List<Run> para : row[c].paras) {
                    double w = 0;
                    for (Run r : para) {
                        int[] info = csInfo.get(r.cs);
                        for (char ch : r.text.toCharArray()) w += charEm(ch) * info[0] * (info[1] == 1 ? 1.04 : 1.0);
                    }
                    natural[c] = Math.max(natural[c], w + 2 * padX + mm(1));
                }
            }
        }
        int[] widths = new int[cols];
        boolean[] fixed = new boolean[cols];
        int remaining = CONTENT_W;
        int open = cols;
        boolean changed = true;
        while (changed && open > 0) {
            changed = false;
            double share = (double) remaining / open;
            for (int c = 0; c < cols; c++) {
                if (!fixed[c] && natural[c] <= share) {
                    widths[c] = (int) Math.ceil(natural[c]);
                    fixed[c] = true;
                    remaining -= widths[c];
                    open--;
                    changed = true;
                }
            }
        }
        double openNatural = 0;
        for (int c = 0; c < cols; c++) if (!fixed[c]) openNatural += natural[c];
        if (open == 0) {
            // 모두 짧으면 비율대로 늘려 본문 폭을 채운다.
            double total = 0;
            for (double v : natural) total += v;
            for (int c = 0; c < cols; c++) widths[c] = (int) (CONTENT_W * natural[c] / total);
        } else {
            for (int c = 0; c < cols; c++) if (!fixed[c]) widths[c] = (int) (remaining * natural[c] / openNatural);
        }
        int sum = 0;
        for (int w : widths) sum += w;
        widths[cols - 1] += CONTENT_W - sum; // 반올림 오차 보정
        return widths;
    }

    void table(List<String[]> rows) {
        int cols = 0;
        for (String[] r : rows) cols = Math.max(cols, r.length);
        CellSpec[][] spec = new CellSpec[rows.size()][cols];
        for (int r = 0; r < rows.size(); r++) {
            for (int c = 0; c < cols; c++) {
                String text = c < rows.get(r).length ? rows.get(r)[c] : "";
                boolean head = r == 0;
                int bf = head ? bfCellHead : (r % 2 == 0 ? bfCellEven : bfCellOdd);
                spec[r][c] = head
                        ? new CellSpec(cellParas(text, csCellHead, csCellHead), psCellCenter, bf)
                        : new CellSpec(cellParas(text, csCell, csCellBold), psCell, bf);
            }
        }
        double padLR = compact ? 1.5 : 1.8, padTB = compact ? 0.9 : 1.2;
        buildTable(spec, autoColumnWidths(spec, mm(padLR)), padLR, padTB);
    }

    void noteBox(List<List<Run>> paras) {
        CellSpec[][] spec = {{new CellSpec(paras, psCell, bfNote)}};
        buildTable(spec, new int[]{CONTENT_W}, compact ? 3 : 4, compact ? 2 : 3);
    }

    // ================================================================ 줄 배치(LINE_SEG)
    /** 맑은 고딕 기준 대략적인 글자 폭(em). 글자가 넘치지 않도록 약간 넉넉하게 잡는다. */
    static double charEm(char ch) {
        if (ch >= 0xAC00 && ch <= 0xD7A3) return 1.0;
        if (Character.isLowSurrogate(ch)) return 0;
        if (ch == ' ') return 0.30;
        if (ch >= '0' && ch <= '9') return 0.57;
        if (ch >= 'a' && ch <= 'z') return "ijlft".indexOf(ch) >= 0 ? 0.32 : ("mw".indexOf(ch) >= 0 ? 0.85 : 0.56);
        if (ch >= 'A' && ch <= 'Z') return "MW".indexOf(ch) >= 0 ? 0.90 : 0.68;
        if (".,:;'!|\"".indexOf(ch) >= 0) return 0.32;
        if ("()[]/-".indexOf(ch) >= 0) return 0.40;
        if ("+~=<>%&*#".indexOf(ch) >= 0) return 0.70;
        if (ch == '·') return 0.55;
        return 1.0; // ★ ☆ ⚠ • — → 한자 등
    }

    static class Line { int start; int end; int size; }

    /** 한 문단을 줄로 나눈다(어절 단위). firstW/restW: 첫 줄/나머지 줄 가용 폭. */
    List<Line> breakLines(List<Run> runs, int firstW, int restW) {
        StringBuilder sb = new StringBuilder();
        List<Integer> sizes = new ArrayList<>();
        List<Double> widths = new ArrayList<>();
        for (Run r : runs) {
            int[] info = csInfo.get(r.cs);
            for (char ch : r.text.toCharArray()) {
                sb.append(ch);
                sizes.add(info[0]);
                widths.add(charEm(ch) * info[0] * (info[1] == 1 ? 1.04 : 1.0));
            }
        }
        String s = sb.toString();
        int n = s.length();
        int defaultSize = runs.isEmpty() ? pt(11) : csInfo.get(runs.get(0).cs)[0];
        List<Line> lines = new ArrayList<>();
        int lineStart = 0;
        do {
            int avail = lines.isEmpty() ? firstW : restW;
            double w = 0;
            int i = lineStart, lastBreak = -1;
            while (i < n) {
                char ch = s.charAt(i);
                if (ch == ' ') { w += widths.get(i); i++; lastBreak = i; continue; }
                if (w + widths.get(i) > avail && i > lineStart && !Character.isLowSurrogate(ch)) break;
                w += widths.get(i);
                i++;
            }
            int end = (i >= n) ? n : (lastBreak > lineStart ? lastBreak : i); // 어절이 한 줄보다 길면 글자 단위로 자른다
            Line ln = new Line();
            ln.start = lineStart;
            ln.end = end;
            int size = 0;
            for (int k = lineStart; k < end; k++) size = Math.max(size, sizes.get(k));
            ln.size = size == 0 ? defaultSize : size;
            lines.add(ln);
            lineStart = end;
        } while (lineStart < n);
        return lines;
    }

    /** 줄의 (단 시작 기준 x 위치, 가용 폭) — 한글의 들여쓰기/내어쓰기 규칙을 따른다. */
    int[] lineGeometry(int paraShape, int width, boolean first) {
        int[] ps = psInfo.get(paraShape);
        int left = ps[0], indent = ps[1];
        int start = left;
        if (indent > 0 && first) start = left + indent;
        if (indent < 0 && !first) start = left - indent;
        return new int[]{start, width - start};
    }

    int lineSpacing(int size, int pct) { return size * (pct - 100) / 100; }

    /** 문단 하나의 높이(위·아래 간격과 마지막 줄 간격 포함). */
    int measureHeight(List<Run> runs, int paraShape, int width) {
        int[] ps = psInfo.get(paraShape);
        List<Line> lines = breakLines(runs, lineGeometry(paraShape, width, true)[1], lineGeometry(paraShape, width, false)[1]);
        int h = ps[2];
        for (Line ln : lines) h += ln.size + lineSpacing(ln.size, ps[4]);
        return h + ps[3];
    }

    /** 문단 높이. firstLineOnly면 첫 줄(또는 개체)까지만. */
    int blockHeight(Layout lo, int width, boolean firstLineOnly) {
        int[] ps = psInfo.get(lo.paraShape);
        if (lo.objHeight >= 0) return ps[2] + lo.objHeight + (firstLineOnly ? 0 : ps[3]);
        List<Line> lines = breakLines(lo.runs, lineGeometry(lo.paraShape, width, true)[1], lineGeometry(lo.paraShape, width, false)[1]);
        int h = ps[2];
        for (Line ln : lines) {
            h += ln.size + lineSpacing(ln.size, ps[4]);
            if (firstLineOnly) return h;
        }
        return h + ps[3];
    }

    /**
     * 문단 목록의 줄 배치를 계산해 LINE_SEG를 채운다.
     * paginate=true면 쪽 높이를 넘을 때 세로 위치를 0으로 돌리고(새 쪽) {쪽 수, 마지막 쪽 사용 높이}를 돌려준다.
     */
    int[] layoutList(ParagraphListInterface list, int width, boolean paginate) {
        int y = 0, pages = 1;
        boolean pageTop = true;
        for (int pi = 0; pi < list.getParagraphCount(); pi++) {
            Paragraph p = list.getParagraph(pi);
            Layout lo = layouts.get(p);
            if (lo == null) continue;
            int[] ps = psInfo.get(lo.paraShape);
            // '다음 문단과 함께': 이 문단 + 다음 문단 첫 줄(또는 개체)이 남은 쪽에 안 들어가면 쪽을 넘긴다.
            if (paginate && !pageTop && ps[5] == 1 && pi + 1 < list.getParagraphCount()) {
                Layout next = layouts.get(list.getParagraph(pi + 1));
                int need = blockHeight(lo, width, false);
                if (next != null) need += blockHeight(next, width, true);
                if (y + need > BODY_H) { y = 0; pageTop = true; pages++; }
            }
            y += pageTop ? 0 : ps[2];
            p.createLineSeg();
            if (lo.objHeight >= 0) {
                if (paginate && !pageTop && y + lo.objHeight > BODY_H) { y = 0; pageTop = true; pages++; }
                addSeg(p, 0, y, lo.objHeight, lo.objHeight, 0, 0, width, pageTop && paginate);
                y += lo.objHeight;
                pageTop = false;
            } else {
                int[] g1 = lineGeometry(lo.paraShape, width, true), g2 = lineGeometry(lo.paraShape, width, false);
                List<Line> lines = breakLines(lo.runs, g1[1], g2[1]);
                for (int li = 0; li < lines.size(); li++) {
                    Line ln = lines.get(li);
                    int spacing = lineSpacing(ln.size, ps[4]);
                    if (paginate && !pageTop && y + ln.size > BODY_H) { y = 0; pageTop = true; pages++; }
                    int[] g = li == 0 ? g1 : g2;
                    int textStart = li == 0 ? 0 : lo.textOffset + ln.start;
                    addSeg(p, textStart, y, ln.size, ln.size, spacing, g[0], g[1], pageTop && paginate);
                    y += ln.size + spacing;
                    pageTop = false;
                }
            }
            y += ps[3];
        }
        return new int[]{pages, Math.min(y, BODY_H)};
    }

    void addSeg(Paragraph p, int textStart, int y, int lineH, int textH, int spacing, int colStart, int segW, boolean firstOnPage) {
        LineSegItem it = p.getLineSeg().addNewLineSegItem();
        it.setTextStartPosition(textStart);
        it.setLineVerticalPosition(y);
        it.setLineHeight(lineH);
        it.setTextPartHeight(textH);
        it.setDistanceBaseLineToLineVerticalPosition((int) Math.round(textH * 0.85));
        it.setLineSpace(spacing);
        it.setStartPositionFromColumn(colStart);
        it.setSegmentWidth(segW);
        it.getTag().setValue(0);
        it.getTag().setFirstSegmentAtLine(true);
        it.getTag().setLastSegmentAtLine(true);
        if (firstOnPage) {
            it.getTag().setFirstLineAtPage(true);
            it.getTag().setFirstLineAtColumn(true);
        }
    }

    /** 문단 헤더의 글자 수·컨트롤 마스크·개수 필드를 채우고 목록의 마지막 문단 표시를 붙인다. */
    void finishList(ParagraphListInterface list) {
        int n = list.getParagraphCount();
        for (int i = 0; i < n; i++) {
            Paragraph p = list.getParagraph(i);
            ParaHeader ph = p.getHeader();
            if (p.getText() == null) p.createText();
            List<HWPChar> chars = p.getText().getCharList();
            if (chars.isEmpty() || chars.get(chars.size() - 1).getCode() != 0x0d) appendText(p.getText(), "");
            long mask = 0;
            for (HWPChar ch : p.getText().getCharList()) {
                if (ch.getType() != HWPCharType.Normal && ch.getCode() != 0x0d) mask |= 1L << ch.getCode();
            }
            ph.getControlMask().setValue(mask);
            ph.setCharacterCount(p.getText().getCharSize());
            if (p.getCharShape() == null) {
                p.createCharShape();
                p.getCharShape().addParaCharShape(0, csBody);
            }
            ph.setCharShapeCount(p.getCharShape().getPositonShapeIdPairList().size());
            if (p.getLineSeg() == null || p.getLineSeg().getLineSegItemList().isEmpty()) {
                p.createLineSeg();
                int size = csInfo.get(csBody)[0];
                addSeg(p, 0, 0, size, size, lineSpacing(size, 160), 0, CONTENT_W, false);
            }
            ph.setLineAlignCount(p.getLineSeg().getLineSegItemList().size());
            ph.setLastInList(i == n - 1);
        }
    }
}
