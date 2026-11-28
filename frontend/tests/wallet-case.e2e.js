async (page) => {
  // Chạy qua playwright-cli run-code --filename trên một bản mới dùng DB riêng.
  const start = new URL(page.url());
  if (!["localhost", "127.0.0.1"].includes(start.hostname)) {
    throw new Error("Bài E2E chỉ chạy trên bản cục bộ dùng dữ liệu thử.");
  }
  const base = start.origin;
  const button = (scope, name) => scope.getByRole("button", { name, exact: true });
  const text = (scope, value) => scope.getByText(value, { exact: true });
  const visible = (locator) => locator.waitFor({ state: "visible", timeout: 15000 });
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  const completed = [];

  await button(page, "Đăng nhập").click();
  const balance = page.getByRole("region", { name: "Số dư ví" });
  await visible(text(balance, "5.000.000đ"));
  assert(await button(page, "Đặt lại dữ liệu demo").count() === 0, "Reset phải tắt trên bản công khai.");
  const incoming = page.locator(".txn").filter({ hasText: "Nhận từ Trần Thị Bình" });
  const id = (await incoming.innerText()).match(/#(\d+)/)?.[1];
  assert(id, "Mã giao dịch đến phải hiện trong lịch sử.");
  const receipt = page.getByRole("region", { name: "Đối chiếu biên lai" });
  const code = receipt.getByLabel("Mã giao dịch ví");
  const amount = receipt.getByLabel("Số tiền trên biên lai (đ)");
  await code.fill(`#${id}`);
  await amount.fill("200.000");
  await button(receipt, "Đối chiếu").click();
  await visible(text(receipt, "Sổ ví đã ghi nhận khoản tiền"));
  await amount.fill("250.000");
  await button(receipt, "Đối chiếu").click();
  await visible(text(receipt, "Số tiền trên biên lai khác sổ ví"));
  await code.fill("9007199254740991");
  await button(receipt, "Đối chiếu").click();
  await visible(text(receipt, "Chưa thấy mã này trong các khoản tiền đến"));
  await visible(text(balance, "5.000.000đ"));
  completed.push("Đối chiếu trùng khớp, sai số tiền, thiếu giao dịch và giữ nguyên số dư");

  const fillTransfer = async (phone, value) => {
    await page.getByLabel("Số điện thoại người nhận").fill(phone);
    await page.getByLabel("Số tiền (đ)", { exact: true }).fill(value);
    await button(page, "Kiểm tra giao dịch").click();
  };
  await fillTransfer("0901000002", "125.000");
  await button(page, "Xác nhận chuyển").click();
  await visible(text(balance, "4.875.000đ"));
  await visible(text(page, "Chuyển cho Trần Thị Bình"));
  completed.push("Chuyển tiền thông thường và cập nhật ví");

  await button(page, "Mô phỏng kịch bản lừa đảo").click();
  await visible(page.getByRole("heading", { name: "Cảnh báo người lạ", exact: true }));
  const sample = await page.request.get(`${base}/samples/mau_wrong.png`);
  assert(sample.ok(), "Mẫu ảnh phải tải được.");
  await page.getByLabel("Tin nhắn cần phân tích").fill("Họ nhắn chuyển nhầm rồi yêu cầu trả vào một tài khoản khác.");
  await page.locator('input[type="file"]').setInputFiles({ name: "mau_wrong.png", mimeType: "image/png", buffer: await sample.body() });
  const consent = page.getByRole("checkbox", { name: /Tôi đồng ý/ });
  await visible(consent);
  await consent.check();
  await button(page, "Phân tích").click();
  await visible(page.getByRole("meter", { name: "Điểm rủi ro" }));
  await visible(page.locator(".bubble.assistant").last().filter({ hasText: /Mức rủi ro/ }));
  completed.push("Phân tích tin nhắn và ảnh với chế độ trả lời mẫu");

  await button(page, "Kiểm tra người nhận tiền trả lại").click();
  await fillTransfer("0987000222", "3.000.000");
  await visible(page.getByRole("heading", { name: "Người nhận khác người đã gửi tiền", exact: true }));
  assert(await button(page, "Xác nhận chuyển").count() === 0, "Giao dịch lệch người nhận phải bị chặn.");
  await button(page, "Gửi cho nhân viên kiểm tra").click();
  await visible(text(balance, "7.875.000đ"));
  const report = page.getByRole("status").filter({ hasText: "Đã lưu lần đối chiếu" });
  await visible(report);
  const caseId = (await report.innerText()).match(/#(\d+)/)?.[1];
  assert(caseId, "Ca phải có mã để mở ở cổng nhân viên.");
  await button(page, "Xem ca trong Trợ lý AI").click();
  const progress = page.getByRole("list", { name: "Tiến độ hồ sơ" });
  await visible(text(progress, "Đã tiếp nhận hồ sơ"));

  const staff = await page.context().newPage();
  try {
    await staff.goto(base);
    await button(staff, "Nhân viên 1").click();
    await button(staff, "Đăng nhập").click();
    await button(staff, `Xem ca #${caseId}`).click();
    await visible(text(staff, "Đối chiếu người nhận"));
    await page.bringToFront();
    await visible(text(progress, "Nhân viên đã bắt đầu kiểm tra"));
    await button(page, "Kiểm tra người nhận tiền trả lại").click();
    const caseNotice = page.getByRole("complementary", { name: "Hồ sơ của giao dịch" });
    await visible(text(caseNotice, "Nhân viên đang xác minh giao dịch này."));
    await visible(text(balance, "7.875.000đ"));
    await button(staff, "Không nguy hiểm").click();
    await page.bringToFront();
    await visible(text(caseNotice, "Hồ sơ đã có kết luận. Hãy xem lại trước khi hoàn."));
    await button(caseNotice, `Xem hồ sơ #${caseId}`).click();
    await visible(text(progress, "Đã có kết luận"));
    await visible(page.getByRole("button", { name: "Độ nguy hiểm thấp", exact: true }));
    assert(await progress.locator("time").count() === 3, "Các mốc đã thực hiện phải có thời gian.");
    completed.push("Chặn chuyển trả lệch người nhận, gửi hồ sơ, nhân viên xác minh và người dùng nhận kết luận");
  } finally {
    await staff.close();
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await visible(text(progress, "Đã có kết luận"));
  await button(page, "Tổng quan").click();
  await button(page, `Đối chiếu hoàn tiền #${id}`).click();
  await fillTransfer("0901000002", "75.000");
  await visible(text(page, "Còn có thể hoàn: 200.000đ"));
  await button(page, "Xác nhận chuyển").click();
  await visible(text(balance, "7.800.000đ"));
  await button(page, `Đối chiếu hoàn tiền #${id}`).click();
  await fillTransfer("0901000002", "200.000");
  await visible(text(page, "Đã hoàn qua đối chiếu: 75.000đ"));
  await visible(text(page, "Còn có thể hoàn: 125.000đ"));
  assert(await button(page, "Xác nhận chuyển").count() === 0, "Phải chặn yêu cầu vượt phần còn lại.");
  completed.push("Hoàn một phần, đối chiếu lại số còn có thể hoàn và chặn hoàn vượt");
  await code.fill("9007199254740991");
  await amount.fill("200.000");
  await button(receipt, "Đối chiếu").click();
  await visible(text(receipt, "Chưa thấy mã này trong các khoản tiền đến"));
  const darkToggle = button(page, "Chế độ tối");
  if (await darkToggle.getAttribute("aria-pressed") !== "true") await darkToggle.click();
  assert(await darkToggle.getAttribute("aria-pressed") === "true", "Chế độ tối phải được bật.");
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    assert(scrollWidth === width, `Ví tràn ngang tại ${width} px.`);
  }
  completed.push("Kiểm tra tiến độ và biên lai trên điện thoại, dark mode ở 390 và 320 px");
  await button(page, "Túi mực số").click();
  await button(page, "Chuyển cho B").click();
  await visible(text(page, "Đã ghi nhận giao dịch"));
  assert(await button(page, "Chia từ B sang 5 ví").count() === 0, "Người gửi không được điều khiển Radar.");
  async function openRadar(role, number) {
    const investigator = await page.context().newPage();
    await investigator.goto(base);
    await button(investigator, role).click();
    await button(investigator, "Đăng nhập").click();
    await button(investigator, "Radar dòng tiền").click();
    await button(investigator, `Mở Radar #${number}`).click();
    return investigator;
  }
  const radar = await openRadar("Nhân viên 1", 1);
  await button(radar, "Chia từ B sang 5 ví").click();
  await visible(radar.getByRole("status").filter({hasText:"Ví C đang có 800.000đ"}));
  await radar.getByLabel("Nơi rút hoặc thanh toán").selectOption("Cửa hàng");
  await button(radar, "Thử thanh toán ra ngoài").click();
  await visible(text(radar, "G · khóa"));
  await radar.close();
  await page.bringToFront();
  await visible(text(page, "Đã hoàn tiền"));
  assert(await text(page, "G · khóa").count() === 0, "Không tiết lộ ví bị khóa cho người gửi.");
  assert(await page.evaluate(() => document.documentElement.scrollWidth) === 320, "Màn hình túi mực bị tràn ngang.");
  completed.push("Ký quỹ, chia 5 nhánh, chặn cổng cửa hàng và hoàn tiền trong mô phỏng");
  await button(page, "Bắt đầu phiên mới").click();
  await button(page, "Chuyển cho B").click();
  await button(page, "Tôi bị ép chuyển tiền").click();
  await visible(text(page, "Đang chờ xác minh"));
  assert(await button(page, "Chuyển tiếp").count() === 0, "Phải dừng luân chuyển khi đang xác minh.");
  const secondRadar = await openRadar("Nhân viên 1", 2);
  await button(secondRadar, "Xác nhận giao dịch hợp lệ").click();
  await visible(text(secondRadar, "Đã thanh quyết toán"));
  await secondRadar.close();
  await page.bringToFront();
  await visible(text(page, "Đã thanh quyết toán"));
  completed.push("Báo bị ép chuyển, giữ quỹ chờ kiểm tra và thanh toán khi xác minh hợp lệ");
  await button(page, "Tổng quan").click();
  await page.getByLabel("Số điện thoại người nhận").fill("0901000002");
  await page.getByLabel("Số tiền (đ)", {exact:true}).fill("12.000");
  const incomingResult = await page.evaluate(async () => {
    const token = JSON.parse(sessionStorage.getItem("scamshield_session")).access_token;
    const response = await fetch("/demo/simulate", {method:"POST",headers:{Authorization:"Bearer " + token}});
    return response.json();
  });
  await visible(button(page, `Xem giao dịch #${incomingResult.txn_id}`));
  assert(await page.getByLabel("Số tiền (đ)", {exact:true}).inputValue() === "12.000", "Cảnh báo đến phải giữ bản nháp.");
  await button(page, `Xem giao dịch #${incomingResult.txn_id}`).click();
  await visible(page.getByRole("heading", {name:"Cảnh báo người lạ",exact:true}));
  completed.push("Khoản tiền lạ đến khi đang nhập giữ nguyên bản nháp cho đến khi người dùng chọn xem");
  await button(page, "Thử chuyển trả với Túi mực số").click();
  await button(page, "Bắt đầu phiên mới").click();
  await button(page, "Chuyển trả có bảo vệ").click();
  await button(page, "Hỏi AI về lượt #3").click();
  await button(page, "Tôi bị ép chuyển tiền · #3").click();
  await visible(text(page, "Đang chờ xác minh"));
  completed.push("Mở Túi mực số từ giao dịch đang chat và gửi báo cáo từ khung trò chuyện");
  return completed;
}
