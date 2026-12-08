// Headless Ghidra 12.2 exporter for Olympus SP-550UZ (Section 1 ARM code @ 0x40000000).
// Emits deterministic JSONL records (func, cfg, xref, decomp) to args[0].
// Optional args[1]: "<startHex>-<endHex>" to restrict decompilation range; otherwise prioritizes
// core 0x40000000..0x40040000 + key known entry points, then continues up to a 150s cap.
// @category Analysis

import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.util.*;

import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.block.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.*;

public class GhidraExportScript extends GhidraScript {

	private static String esc(String s) {
		if (s == null) return "";
		StringBuilder sb = new StringBuilder(s.length() + 16);
		for (int i = 0; i < s.length(); i++) {
			char c = s.charAt(i);
			switch (c) {
				case '"': sb.append("\\\""); break;
				case '\\': sb.append("\\\\"); break;
				case '\n': sb.append("\\n"); break;
				case '\r': sb.append("\\r"); break;
				case '\t': sb.append("\\t"); break;
				default:
					if (c < 0x20) {
						sb.append(String.format("\\u%04x", (int) c));
					} else {
						sb.append(c);
					}
			}
		}
		return sb.toString();
	}

	private String modeAt(ProgramContext ctx, Register tmode, Address addr) {
		if (ctx == null || tmode == null) return "ARM";
		BigInteger v = ctx.getValue(tmode, addr, false);
		return (v != null && v.intValue() != 0) ? "Thumb" : "ARM";
	}

	@Override
	protected void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 1) {
			printerr("Usage: GhidraExportScript.java <output.jsonl> [decomp_start-decomp_end]");
			return;
		}
		File outFile = new File(args[0]);
		if (outFile.getParentFile() != null) outFile.getParentFile().mkdirs();

		long rangeStart = -1L, rangeEnd = -1L;
		if (args.length >= 2 && args[1].contains("-")) {
			String[] parts = args[1].split("-", 2);
			rangeStart = Long.decode(parts[0]);
			rangeEnd = Long.decode(parts[1]);
		}

		long t0 = System.currentTimeMillis();
		FunctionManager fm = currentProgram.getFunctionManager();
		ProgramContext ctx = currentProgram.getProgramContext();
		Register tmode = currentProgram.getLanguage().getRegister("TMode");
		BasicBlockModel bbm = new BasicBlockModel(currentProgram);
		ReferenceManager rm = currentProgram.getReferenceManager();

		Set<Long> priorityAddrs = new HashSet<>(Arrays.asList(
			0x40000000L, 0x40000800L, 0x40000988L, 0x40000ADCL,
			0x40002348L, 0x400060ECL, 0x400061BCL, 0x400066B0L, 0x4000F6B4L,
			0x400D4AC0L, 0x401247FCL, 0x4014B264L, 0x4014BB18L, 0x4014BFC0L,
			0x401501B4L, 0x40150540L, 0x40176B38L, 0x4019E1E8L, 0x4019E4C0L,
			0x4019E6B8L, 0x401B32F4L, 0x40291694L, 0x4030374CL, 0x40396A1CL
		));

		List<Function> allFuncs = new ArrayList<>();
		FunctionIterator fit = fm.getFunctions(true);
		while (fit.hasNext()) {
			allFuncs.add(fit.next());
		}

		int funcCount = 0, cfgCount = 0, xrefCount = 0, decompCount = 0;

		try (BufferedWriter bw = new BufferedWriter(
				new OutputStreamWriter(new FileOutputStream(outFile), StandardCharsets.UTF_8))) {

			// 1. Functions + CFG edges
			for (Function fn : allFuncs) {
				monitor.checkCancelled();
				long entry = fn.getEntryPoint().getOffset();
				long size = fn.getBody().getNumAddresses();
				String mode = modeAt(ctx, tmode, fn.getEntryPoint());
				bw.write(String.format(
					"{\"type\":\"func\",\"addr\":%d,\"name\":\"%s\",\"size\":%d,\"thunk\":%s,\"mode\":\"%s\"}\n",
					entry, esc(fn.getName()), size, fn.isThunk() ? "true" : "false", mode));
				funcCount++;

				CodeBlockIterator cbi = bbm.getCodeBlocksContaining(fn.getBody(), monitor);
				while (cbi.hasNext()) {
					CodeBlock cb = cbi.next();
					long fromBB = cb.getFirstStartAddress().getOffset();
					CodeBlockReferenceIterator dests = cb.getDestinations(monitor);
					while (dests.hasNext()) {
						CodeBlockReference ref = dests.next();
						Address da = ref.getDestinationAddress();
						if (da != null && fn.getBody().contains(da)) {
							bw.write(String.format(
								"{\"type\":\"cfg\",\"func\":%d,\"from\":%d,\"to\":%d,\"kind\":\"%s\"}\n",
								entry, fromBB, da.getOffset(), esc(ref.getFlowType().getName())));
							cfgCount++;
						}
					}
				}
			}

			// 2. References within/from loaded memory blocks
			for (MemoryBlock blk : currentProgram.getMemory().getBlocks()) {
				if (!blk.isInitialized()) continue;
				AddressIterator aiter = rm.getReferenceSourceIterator(blk.getStart(), true);
				while (aiter.hasNext()) {
					monitor.checkCancelled();
					Address srcAddr = aiter.next();
					if (!blk.contains(srcAddr)) break;
					Function sf = fm.getFunctionContaining(srcAddr);
					Long sfAddr = (sf != null) ? sf.getEntryPoint().getOffset() : null;
					String srcMode = modeAt(ctx, tmode, srcAddr);
					for (Reference r : rm.getReferencesFrom(srcAddr)) {
						Address toAddr = r.getToAddress();
						if (!toAddr.isMemoryAddress()) continue;
						RefType rt = r.getReferenceType();
						String kind;
						if (rt.isCall()) {
							kind = rt.isComputed() ? "indirect_call" : "call";
						} else if (rt.isJump()) {
							if (rt.isComputed()) kind = "branch";
							else if (sf != null && !sf.getBody().contains(toAddr) && fm.getFunctionAt(toAddr) != null)
								kind = "tailcall";
							else kind = "branch";
						} else if (rt.isWrite()) {
							kind = "write";
						} else if (rt.isRead()) {
							kind = "read";
						} else if (rt.isData()) {
							kind = "literal";
						} else {
							continue;
						}
						String dstMode = modeAt(ctx, tmode, toAddr);
						bw.write(String.format(
							"{\"type\":\"xref\",\"src\":%d,\"dst\":%d,\"kind\":\"%s\",\"src_mode\":\"%s\",\"dst_mode\":\"%s\",\"src_func\":%s}\n",
							srcAddr.getOffset(), toAddr.getOffset(), kind, srcMode, dstMode,
							sfAddr != null ? sfAddr.toString() : "null"));
						xrefCount++;
					}
				}
			}

			// 3. Decompilation (core 0x40000000..0x40040000 + priority first, then rest up to 150s wall cap)
			DecompInterface ifc = new DecompInterface();
			ifc.toggleCCode(true);
			ifc.toggleSyntaxTree(false);
			ifc.setSimplificationStyle("decompile");
			if (ifc.openProgram(currentProgram)) {
				try {
					List<Function> order = new ArrayList<>();
					if (rangeStart >= 0 && rangeEnd >= rangeStart) {
						for (Function fn : allFuncs) {
							long a = fn.getEntryPoint().getOffset();
							if (a >= rangeStart && a <= rangeEnd) order.add(fn);
						}
					} else {
						List<Function> rest = new ArrayList<>();
						for (Function fn : allFuncs) {
							long a = fn.getEntryPoint().getOffset();
							if (a <= 0x40040000L || priorityAddrs.contains(a)) order.add(fn);
							else rest.add(fn);
						}
						order.addAll(rest);
					}
					long deadline = t0 + 150_000L;
					for (Function fn : order) {
						monitor.checkCancelled();
						if (rangeStart < 0 && System.currentTimeMillis() > deadline) {
							println("GhidraExportScript: decomp 150s cap reached after " + decompCount + " functions");
							break;
						}
						DecompileResults res = ifc.decompileFunction(fn, 5, monitor);
						if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null) {
							String c = res.getDecompiledFunction().getC();
							if (c != null && !c.isEmpty()) {
								bw.write(String.format("{\"type\":\"decomp\",\"func\":%d,\"c\":\"%s\"}\n",
									fn.getEntryPoint().getOffset(), esc(c)));
								decompCount++;
							}
						}
					}
				} finally {
					ifc.dispose();
				}
			}
		}

		println(String.format("GhidraExportScript done in %d ms: funcs=%d cfg=%d xrefs=%d decomp=%d",
			System.currentTimeMillis() - t0, funcCount, cfgCount, xrefCount, decompCount));
	}
}
