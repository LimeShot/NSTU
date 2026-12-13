using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace MemoryBenchmark;

internal static unsafe class Program
{
    private const int O_RDWR = 0x0002;
    private const int O_CREAT = 0x0040;
    private const int O_TRUNC = 0x0200;
    private const int O_DIRECT = 0x4000;
    private const uint FileMode600 = 0x180;
    private const nuint Alignment = 4096;
    private const long RamTargetBytes = 256L * 1024 * 1024;

    private sealed class Options
    {
        public string MemoryType { get; set; } = "RAM";
        public long BlockSize { get; set; } = 1024;
        public long BufferSize { get; set; } = 4096;
        public int LaunchCount { get; set; } = 10;
        public string Path { get; set; } = ".";
        public string CsvPath { get; set; } = "memory_results.csv";
    }

    private readonly record struct Measurement(double WriteTime, double ReadTime);

    [DllImport("libc", SetLastError = true, EntryPoint = "open")]
    private static extern int Open(string pathname, int flags, uint mode);

    [DllImport("libc", SetLastError = true, EntryPoint = "write")]
    private static extern nint Write(int fd, nint buffer, nuint count);

    [DllImport("libc", SetLastError = true, EntryPoint = "read")]
    private static extern nint Read(int fd, nint buffer, nuint count);

    [DllImport("libc", SetLastError = true, EntryPoint = "lseek")]
    private static extern long Seek(int fd, long offset, int whence);

    [DllImport("libc", SetLastError = true, EntryPoint = "fdatasync")]
    private static extern int DataSync(int fd);

    [DllImport("libc", SetLastError = true, EntryPoint = "close")]
    private static extern int Close(int fd);

    public static int Main(string[] args)
    {
        try
        {
            Options options = ParseArguments(args);
            var writeTimes = new List<double>(options.LaunchCount);
            var readTimes = new List<double>(options.LaunchCount);

            for (int launch = 1; launch <= options.LaunchCount; launch++)
            {
                Measurement measurement = options.MemoryType == "RAM"
                    ? MeasureRam(options.BlockSize)
                    : MeasureFile(options, launch);

                writeTimes.Add(measurement.WriteTime);
                readTimes.Add(measurement.ReadTime);
                AppendResult(options, launch, measurement, writeTimes, readTimes);
            }

            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"MemoryTest: {error.Message}");
            return 1;
        }
    }

    private static Options ParseArguments(string[] args)
    {
        var options = new Options();
        for (int index = 0; index < args.Length; index += 2)
        {
            if (index + 1 >= args.Length)
                throw new ArgumentException($"Не указано значение для {args[index]}");

            string value = args[index + 1];
            switch (args[index])
            {
                case "-m":
                case "--memory-type":
                    options.MemoryType = value;
                    break;
                case "-b":
                case "--block-size":
                    options.BlockSize = ParseSize(value);
                    break;
                case "-l":
                case "--launch-count":
                    options.LaunchCount = int.Parse(value, CultureInfo.InvariantCulture);
                    break;
                case "-s":
                case "--buffer-size":
                    options.BufferSize = ParseSize(value);
                    break;
                case "-p":
                case "--path":
                    options.Path = value;
                    break;
                case "-o":
                case "--csv":
                    options.CsvPath = value;
                    break;
                default:
                    throw new ArgumentException($"Неизвестный аргумент: {args[index]}");
            }
        }

        if (options.MemoryType is not ("RAM" or "SSD" or "flash"))
            throw new ArgumentException("Тип памяти должен быть RAM, SSD или flash");
        if (options.BlockSize <= 0 || options.BufferSize <= 0 || options.LaunchCount <= 0)
            throw new ArgumentException("Размеры и число испытаний должны быть положительными");

        return options;
    }

    private static long ParseSize(string text)
    {
        string value = text.Trim().ToLowerInvariant();
        long multiplier = 1;

        foreach ((string suffix, long factor) in new[]
        {
            ("mib", 1024L * 1024), ("mb", 1024L * 1024), ("m", 1024L * 1024),
            ("kib", 1024L), ("kb", 1024L), ("k", 1024L)
        })
        {
            if (!value.EndsWith(suffix, StringComparison.Ordinal))
                continue;
            value = value[..^suffix.Length];
            multiplier = factor;
            break;
        }

        return long.Parse(value, CultureInfo.InvariantCulture) * multiplier;
    }

    private static Measurement MeasureRam(long blockSize)
    {
        byte* source = Allocate(blockSize);
        byte* destination = Allocate(blockSize);
        try
        {
            RandomNumberGenerator.Fill(new Span<byte>(source, checked((int)blockSize)));
            NativeMemory.Clear(destination, (nuint)blockSize);

            long repetitions = Math.Clamp(RamTargetBytes / blockSize, 1, 1_048_576);

            long writeStart = Stopwatch.GetTimestamp();
            for (long repeat = 0; repeat < repetitions; repeat++)
            {
                Buffer.MemoryCopy(source, destination, blockSize, blockSize);
            }
            long writeEnd = Stopwatch.GetTimestamp();

            ulong checksum = 0;
            long readStart = Stopwatch.GetTimestamp();
            for (long repeat = 0; repeat < repetitions; repeat++)
            {
                for (long offset = 0; offset < blockSize; offset += sizeof(ulong))
                {
                    checksum ^= *(ulong*)(destination + offset);
                }
            }
            long readEnd = Stopwatch.GetTimestamp();
            GC.KeepAlive(checksum);

            return new Measurement(
                Stopwatch.GetElapsedTime(writeStart, writeEnd).TotalSeconds / repetitions,
                Stopwatch.GetElapsedTime(readStart, readEnd).TotalSeconds / repetitions
            );
        }
        finally
        {
            NativeMemory.AlignedFree(source);
            NativeMemory.AlignedFree(destination);
        }
    }

    private static Measurement MeasureFile(Options options, int launchNumber)
    {
        if (options.BlockSize % (long)Alignment != 0 ||
            options.BufferSize % (long)Alignment != 0)
        {
            throw new ArgumentException(
                "Для прямого ввода-вывода размеры блока и буфера должны быть кратны 4096");
        }

        Directory.CreateDirectory(options.Path);
        string testFile = System.IO.Path.Combine(
            options.Path,
            $".memory_test_{Environment.ProcessId}_{launchNumber}.bin");

        byte* source = Allocate(options.BlockSize);
        byte* destination = Allocate(options.BlockSize);
        RandomNumberGenerator.Fill(new Span<byte>(source, checked((int)options.BlockSize)));

        int fd = Open(testFile, O_CREAT | O_TRUNC | O_RDWR | O_DIRECT, FileMode600);
        if (fd < 0)
        {
            NativeMemory.AlignedFree(source);
            NativeMemory.AlignedFree(destination);
            ThrowLastError($"Не удалось создать {testFile}");
        }

        try
        {
            long writeStart = Stopwatch.GetTimestamp();
            WriteAll(fd, source, options.BlockSize, options.BufferSize);
            if (DataSync(fd) != 0)
                ThrowLastError("Ошибка fdatasync");
            long writeEnd = Stopwatch.GetTimestamp();

            if (Seek(fd, 0, 0) < 0)
                ThrowLastError("Ошибка lseek");

            long readStart = Stopwatch.GetTimestamp();
            ReadAll(fd, destination, options.BlockSize, options.BufferSize);
            long readEnd = Stopwatch.GetTimestamp();

            return new Measurement(
                Stopwatch.GetElapsedTime(writeStart, writeEnd).TotalSeconds,
                Stopwatch.GetElapsedTime(readStart, readEnd).TotalSeconds
            );
        }
        finally
        {
            Close(fd);
            File.Delete(testFile);
            NativeMemory.AlignedFree(source);
            NativeMemory.AlignedFree(destination);
        }
    }

    private static byte* Allocate(long size)
    {
        void* pointer = NativeMemory.AlignedAlloc((nuint)size, Alignment);
        if (pointer == null)
            throw new OutOfMemoryException($"Не удалось выделить {size} байт");
        return (byte*)pointer;
    }

    private static void WriteAll(int fd, byte* data, long size, long bufferSize)
    {
        long offset = 0;
        while (offset < size)
        {
            long chunk = Math.Min(bufferSize, size - offset);
            nint written = Write(fd, (nint)(data + offset), (nuint)chunk);
            if (written < 0)
                ThrowLastError("Ошибка write");
            offset += (long)written;
        }
    }

    private static void ReadAll(int fd, byte* data, long size, long bufferSize)
    {
        long offset = 0;
        while (offset < size)
        {
            long chunk = Math.Min(bufferSize, size - offset);
            nint count = Read(fd, (nint)(data + offset), (nuint)chunk);
            if (count < 0)
                ThrowLastError("Ошибка read");
            if (count == 0)
                throw new EndOfStreamException("Неожиданный конец тестового файла");
            offset += (long)count;
        }
    }

    private static void ThrowLastError(string message)
    {
        int errorCode = Marshal.GetLastPInvokeError();
        throw new IOException($"{message}: {new Win32Exception(errorCode).Message}");
    }

    private static double Mean(IReadOnlyList<double> values) => values.Average();

    private static double StandardDeviation(IReadOnlyList<double> values)
    {
        if (values.Count < 2)
            return 0;
        double average = Mean(values);
        double squaredSum = values.Sum(value => Math.Pow(value - average, 2));
        return Math.Sqrt(squaredSum / (values.Count - 1));
    }

    private static void AppendResult(
        Options options,
        int launchNumber,
        Measurement measurement,
        IReadOnlyList<double> writeTimes,
        IReadOnlyList<double> readTimes)
    {
        bool needsHeader = !File.Exists(options.CsvPath) ||
                           new FileInfo(options.CsvPath).Length == 0;
        using var output = new StreamWriter(options.CsvPath, append: true);
        if (needsHeader)
        {
            output.WriteLine(
                "MemoryType;BlockSize;ElementType;BufferSize;LaunchNum;Timer;" +
                "WriteTime;AverageWriteTime;WriteBandwidth;AbsError(write);" +
                "RelError(write);ReadTime;AverageReadTime;ReadBandwidth;" +
                "AbsError(read);RelError(read)");
        }

        double averageWrite = Mean(writeTimes);
        double averageRead = Mean(readTimes);
        double writeError = StandardDeviation(writeTimes);
        double readError = StandardDeviation(readTimes);
        double blockMiB = options.BlockSize / (1024.0 * 1024.0);

        string[] fields =
        {
            options.MemoryType,
            options.BlockSize.ToString(CultureInfo.InvariantCulture),
            "byte",
            options.BufferSize.ToString(CultureInfo.InvariantCulture),
            launchNumber.ToString(CultureInfo.InvariantCulture),
            "Stopwatch",
            Format(measurement.WriteTime),
            Format(averageWrite),
            Format(blockMiB / averageWrite),
            Format(writeError),
            Format(averageWrite > 0 ? writeError / averageWrite * 100 : 0),
            Format(measurement.ReadTime),
            Format(averageRead),
            Format(blockMiB / averageRead),
            Format(readError),
            Format(averageRead > 0 ? readError / averageRead * 100 : 0)
        };
        output.WriteLine(string.Join(';', fields));
    }

    private static string Format(double value) =>
        value.ToString("F9", CultureInfo.InvariantCulture);
}
