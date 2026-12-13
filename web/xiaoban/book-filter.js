/* 年级学期筛选：家长选课、单题练习、知识星图、知识树共用。
 * 选择存在本机（localStorage），网址里的 ?book=g6x 优先，切换页面时保持同一册。
 * 册号与后端 server/curriculum_book.py 一致：g3s = 三年级上册，g6x = 六年级下册。
 */
(function () {
  "use strict";
  var KEY = "xiaoban.book";

  function stored() {
    var fromUrl = new URLSearchParams(location.search).get("book");
    if (fromUrl) return fromUrl;
    try { return localStorage.getItem(KEY) || ""; } catch (error) { return ""; }
  }

  function remember(id) {
    try { localStorage.setItem(KEY, id || ""); } catch (error) { /* 隐私模式下只在本页生效 */ }
    var url = new URL(location.href);
    if (url.searchParams.has("book")) {
      if (id) url.searchParams.set("book", id); else url.searchParams.delete("book");
      history.replaceState(history.state, "", url);
    }
  }

  /** 在 books 里选定当前册：先看网址和本机记录，再看 preferred（如已选课时所在册），否则取第一册。 */
  function pick(books, preferred) {
    var ids = (books || []).map(function (b) { return b.id; });
    var saved = stored();
    if (ids.indexOf(saved) >= 0) return saved;
    if (ids.indexOf(preferred) >= 0) return preferred;
    return ids[0] || "";
  }

  function option(select, value, label, chosen) {
    var item = document.createElement("option");
    item.value = value;
    item.textContent = label;
    item.selected = value === chosen;
    select.appendChild(item);
  }

  /**
   * 在 host 里放「年级」「学期」两个下拉框。
   * onChange(bookId) 在用户切换后调用；返回 {set(bookId)} 便于页面同步。
   */
  function mount(host, books, current, onChange) {
    books = books || [];
    host.replaceChildren();
    host.classList.add("book-filter");
    host.setAttribute("role", "group");
    host.setAttribute("aria-label", "年级学期");

    var gradeBox = document.createElement("label");
    var grade = document.createElement("select");
    grade.setAttribute("aria-label", "年级");
    gradeBox.appendChild(grade);
    var termBox = document.createElement("label");
    var term = document.createElement("select");
    term.setAttribute("aria-label", "学期");
    termBox.appendChild(term);
    host.append(gradeBox, termBox);

    var value = current;

    function find(id) {
      return books.filter(function (b) { return b.id === id; })[0] || books[0];
    }

    function draw() {
      var book = find(value);
      grade.replaceChildren();
      term.replaceChildren();
      if (!book) {
        host.hidden = true;
        return;
      }
      host.hidden = false;
      var grades = [];
      books.forEach(function (b) { if (grades.indexOf(b.grade) < 0) grades.push(b.grade); });
      grades.forEach(function (g) { option(grade, g, g, book.grade); });
      books.filter(function (b) { return b.grade === book.grade; })
        .forEach(function (b) { option(term, b.id, b.term, book.id); });
      grade.disabled = grades.length < 2;
      term.disabled = term.options.length < 2;
    }

    function choose(id) {
      if (!id || id === value) return;
      value = id;
      remember(id);
      draw();
      onChange(id);
    }

    grade.addEventListener("change", function () {
      var same = books.filter(function (b) { return b.grade === grade.value; });
      var keep = same.filter(function (b) { return b.term === find(value).term; })[0];
      choose((keep || same[0]).id);
    });
    term.addEventListener("change", function () { choose(term.value); });

    if (value) remember(value);
    draw();
    return {
      set: function (id) { if (id && id !== value && find(id).id === id) { value = id; remember(id); draw(); } },
      get value() { return value; }
    };
  }

  function label(books, id) {
    var book = (books || []).filter(function (b) { return b.id === id; })[0];
    return book ? book.label : "";
  }

  window.XiaobanBook = { pick: pick, mount: mount, label: label, stored: stored };
})();
